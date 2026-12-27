"""제품마다 시공일이 다른 주문을 날짜별 묶음으로 나누고, 묶음의 완료 표시를 읽고 쓴다."""

from __future__ import annotations

import datetime
from dataclasses import dataclass
from typing import Any, Iterable, Optional

from foms.areas.production_base.schemas.ship_dates import SHIP_BUILD
from foms.areas.production_base.service.factory_marks import DATE_DONE_KEY
from foms.areas.production_base.service.part_progress import complete_state
from foms.areas.production_base.service.ship_dates import ship_dates
from foms.services.drawing_confirm_cleanup import resolve_final_drawing_files
from foms.services.feature_flags import is_production_date_split_enabled
from foms.services.orders.drawing_confirm_partial import file_item_uids
from foms.services.orders.item_construction_done import item_lines
from foms.services.orders.item_no_drawing import is_no_drawing

#: 완료 표시를 쓴 길 — 사람이 단추로 · 밤 자동 넘김 · 마지막 완료가 남은 날까지 함께.
SOURCE_BUTTON = "button"
SOURCE_AUTO = "auto"
SOURCE_FINAL = "final"


@dataclass(frozen=True)
class DateGroup:
    """같은 날 시공하는 제품 묶음 하나(읽기 전용).

    Attributes:
        day: 묶음 날(``YYYY-MM-DD``).
        uids: 묶음 제품의 uid(없으면 ``idx:<위치>``).
        keys: 이날 줄에 보이는 도면 key. 어느 제품에도 안 이어진 도면도 넣는다.
        names: 묶음 제품 이름.
        need_keys: 이 묶음을 완료하려면 끝나야 하는 도면 key. 안 이어진 도면은 마지막 날 묶음에만 넣는다.
        last: 마지막 날 묶음인가.
    """

    day: str
    uids: tuple[str, ...]
    keys: tuple[str, ...]
    names: tuple[str, ...]
    need_keys: tuple[str, ...]
    last: bool


def _sd(sd: Any) -> dict[str, Any]:
    return sd if isinstance(sd, dict) else {}


def _group_items(sd: dict[str, Any]) -> dict[str, list[Any]]:
    """묶음 날 → 그날 제품 줄. 취소한 제품, '도면 없음' 제품, 날을 모르는 제품은 뺀다."""
    raw = sd.get("items") if isinstance(sd.get("items"), list) else []
    by_day: dict[str, list[Any]] = {}
    for line in item_lines(sd):
        item = raw[line.index] if 0 <= line.index < len(raw) else None
        if is_no_drawing(item) or not line.dates:
            continue
        by_day.setdefault(line.dates[0], []).append(line)
    return by_day


def date_groups(sd: Any) -> list[DateGroup]:
    """날짜 묶음 목록(날 순). 날짜를 나눈 주문이 아니면 빈 목록.

    기능이 꺼졌거나, 날이 하나 이하이거나, 확정 도면이 없거나, 앞 날 묶음에 제 도면이 하나도 없으면 나누지 않는다.
    """
    if not is_production_date_split_enabled():
        return []
    sd = _sd(sd)
    by_day = _group_items(sd)
    files = resolve_final_drawing_files(sd)
    if len(by_day) < 2 or not files:
        return []
    days = sorted(by_day)
    day_of_ref: dict[str, str] = {}
    for day, lines in by_day.items():
        for line in lines:
            day_of_ref[line.ref] = day
            if line.uid:
                day_of_ref[line.uid] = day
    # 도면마다 이어진 날들. 빈 집합이면 어느 묶음 제품에도 안 이어진 도면이다
    file_days = [(entry["key"], {day_of_ref[u] for u in file_item_uids(sd, entry) if u in day_of_ref}) for entry in files]
    out: list[DateGroup] = []
    for pos, day in enumerate(days):
        last = pos == len(days) - 1
        own = tuple(key for key, touched in file_days if day in touched)
        if not last and not own:
            # 앞 날 묶음에 제 도면이 없으면 끝낼 도면이 없어 처음부터 '다 됨'이 되고, 만드는 중에도 완료 표시가 써진다.
            # 그래서 나누지 않는다.
            return []
        shown = tuple(key for key, touched in file_days if day in touched or not touched)
        out.append(DateGroup(
            day=day,
            uids=tuple(line.ref for line in by_day[day]),
            keys=shown,
            names=tuple(line.name for line in by_day[day]),
            need_keys=shown if last else own,
            last=last,
        ))
    return out


def groups_for_kind(sd: Any, ship_kind: Any) -> list[DateGroup]:
    """출고일 종류까지 살핀 날짜 묶음. 시공일에 맞춰 나가는 주문만 나눈다.

    지방 주문은 상차일 하루에 다 나가므로 나누지 않는다. 생산 화면 · 날짜 완료 · 밤 넘김 · [제작 완료]가 모두 이 판정을 쓴다.
    """
    return date_groups(sd) if ship_kind == SHIP_BUILD else []


def split_groups(sd: Any, *, regional: Any, loading_date: Any) -> list[DateGroup]:
    """지방 여부와 상차일을 이미 읽은 쪽이 부르는 :func:`groups_for_kind`."""
    groups = date_groups(sd)
    if not groups:
        return []
    ship = ship_dates(sd, regional=bool(regional), loading_date=loading_date, partner_org_id=None, stage_code=None)
    return groups if ship and ship[0][1] == SHIP_BUILD else []


def order_date_groups(order: Any, sd: Any = None) -> list[DateGroup]:
    """주문 한 건의 :func:`split_groups`. ``sd`` 를 주면 그 사본으로 묶는다."""
    return split_groups(_sd(order.structured_data if sd is None else sd),
                        regional=getattr(order, "is_regional", False),
                        loading_date=getattr(order, "shipping_scheduled_date", None))


def split_day_items(order: Any, sd: Any) -> dict[str, list[Any]]:
    """날짜가 갈리는 주문의 묶음 날 → 제품 줄. 기능이 꺼졌거나 날이 하나거나 상차일 주문이면 ``{}``.

    :func:`date_groups` 는 도면이 이어진 뒤에야 나누므로, 도면을 제품에 이어 주는 화면은 이 함수를 쓴다.
    """
    if not is_production_date_split_enabled():
        return {}
    by_day = _group_items(_sd(sd))
    if len(by_day) < 2:
        return {}
    ship = ship_dates(_sd(sd), regional=bool(getattr(order, "is_regional", False)),
                      loading_date=getattr(order, "shipping_scheduled_date", None), partner_org_id=None, stage_code=None)
    return by_day if ship and ship[0][1] == SHIP_BUILD else {}


def is_date_split(sd: Any) -> bool:
    """날짜를 나눈 주문인지."""
    return bool(date_groups(sd))


def group_for_day(sd: Any, day: str, *, groups: Optional[list[DateGroup]] = None) -> Optional[DateGroup]:
    """그날 묶음(없으면 None). ``groups`` 를 주면 다시 계산하지 않는다."""
    for group in date_groups(sd) if groups is None else groups:
        if group.day == day:
            return group
    return None


def _done_table(sd: Any) -> dict[str, Any]:
    production = _sd(sd).get("production")
    table = production.get(DATE_DONE_KEY) if isinstance(production, dict) else None
    return table if isinstance(table, dict) else {}


def _alive(group: DateGroup, entry: Any) -> bool:
    if not isinstance(entry, dict):
        return False
    saved_uids = {str(u) for u in entry.get("uids") or [] if isinstance(u, str)}
    saved_keys = {str(k) for k in entry.get("keys") or [] if isinstance(k, str)}
    return set(group.uids) <= saved_uids and set(group.need_keys) <= saved_keys


def date_done_entry(sd: Any, day: str, *, groups: Optional[list[DateGroup]] = None) -> Optional[dict[str, Any]]:
    """그날 완료 표시가 **살아 있으면** 그 항목, 아니면 None. 새 제품이나 새 도면이 들어오면 표시가 풀린다."""
    group = group_for_day(sd, day, groups=groups)
    if group is None:
        return None
    entry = _done_table(sd).get(day)
    return entry if _alive(group, entry) else None


def date_done_map(sd: Any, *, groups: Optional[list[DateGroup]] = None) -> dict[str, Optional[dict[str, Any]]]:
    """묶음 날마다 살아 있는 완료 표시(없으면 None). 날짜를 나눈 주문이 아니면 빈 dict."""
    groups = date_groups(sd) if groups is None else groups
    table = _done_table(sd)
    return {g.day: (table.get(g.day) if _alive(g, table.get(g.day)) else None) for g in groups}


def remaining_groups(sd: Any, *, groups: Optional[list[DateGroup]] = None) -> list[DateGroup]:
    """아직 완료 표시가 없는 묶음들(날 순)."""
    done = date_done_map(sd, groups=groups)
    return [g for g in (date_groups(sd) if groups is None else groups) if done.get(g.day) is None]


def write_date_done(sd: dict[str, Any], group: DateGroup, user: Any, *, source: str = SOURCE_BUTTON,
                    batch: Optional[str] = None, at_iso: Optional[str] = None) -> dict[str, Any]:
    """그날 완료 표시를 ``sd``(부르는 쪽이 만든 사본)에 쓰고 그 항목을 돌려준다.

    Args:
        sd: 제자리에서 바뀌는 ``structured_data`` 사본.
        group: 그날 묶음.
        user: 누른 사람(밤 자동 넘김은 None).
        source: :data:`SOURCE_BUTTON` · :data:`SOURCE_AUTO` · :data:`SOURCE_FINAL`.
        batch: 밤 자동 넘김 이름(``advance-YYYY-MM-DD``). 되돌리기 도구가 이 이름으로 찾는다.
        at_iso: 때(UTC). 안 주면 지금.
    """
    entry = {"at": at_iso or datetime.datetime.now(datetime.timezone.utc).isoformat(),
             "by": getattr(user, "id", None),
             "by_name": getattr(user, "name", None) or getattr(user, "username", None),
             "uids": list(group.uids), "keys": list(group.need_keys),
             "source": source, "batch": batch}
    production = sd.get("production") if isinstance(sd.get("production"), dict) else {}
    table = dict(production.get(DATE_DONE_KEY)) if isinstance(production.get(DATE_DONE_KEY), dict) else {}
    table[group.day] = entry
    production[DATE_DONE_KEY] = table
    sd["production"] = production
    return entry


def group_complete_state(sd: Any, marks: Iterable[Any], group: DateGroup) -> dict[str, Any]:
    """그 묶음을 완료할 수 있는지. 카드를 안 쓴 주문은 공정 칸이 주문에 하나뿐이라 주문 전체로 판정한다."""
    return complete_state(sd, marks, keys=group.need_keys)


def group_files(row: Any, files: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """그 줄에 놓을 도면. 날짜 묶음 줄(``row['date_group']``)이면 그날 도면만, 아니면 받은 그대로.

    ``row['date_group']`` 은 :class:`DateGroup` 이거나 ``keys`` 를 가진 dict 다.
    """
    group = row.get("date_group") if isinstance(row, dict) else None
    if group is None:
        return files
    keys = group.get("keys") if isinstance(group, dict) else getattr(group, "keys", None)
    wanted = {str(k) for k in keys or ()}
    return [entry for entry in files if str(entry.get("key") or "") in wanted]


def row_finish(row: Any, finish: Optional[dict[str, Any]]) -> dict[str, Any]:
    """카드에 실을 ``{finish, group_day}``. 날짜 완료 단추(``finish['date']``)는 그날 묶음 줄의 카드에만 둔다.

    ``group_day`` 는 화면이 카드를 다시 받아 올 때도 같은 판정을 하도록 싣는다.
    """
    group = row.get("date_group") if isinstance(row, dict) else None
    day = str((group.get("day") if isinstance(group, dict) else getattr(group, "day", None)) or "") if group is not None else ""
    if finish and finish.get("date") and day and finish.get("date") != day:
        finish = None
    return {"finish": finish, "group_day": day}


def key_day(sd: Any, key: str, *, groups: Optional[list[DateGroup]] = None) -> Optional[str]:
    """도면이 보이는 가장 이른 묶음 날. 날짜를 나눈 주문이 아니거나 어느 묶음에도 없으면 None."""
    for group in date_groups(sd) if groups is None else groups:
        if key in group.keys:
            return group.day
    return None


def ready_day(sd: Any, marks: Iterable[Any], key: Optional[str] = None, *,
              groups: Optional[list[DateGroup]] = None) -> Optional[str]:
    """아직 완료 표시가 없는 **앞 날** 묶음 가운데 지금 완료할 수 있는 가장 이른 날(없으면 None).

    마지막 날은 주문 전체의 [제작 완료]로 끝내므로 보지 않는다. ``key`` 를 주면 그 도면이 끝나야 하는 묶음만 본다.
    """
    groups = date_groups(sd) if groups is None else groups
    if not groups:
        return None
    marks = list(marks)
    for group in remaining_groups(sd, groups=groups):
        if group.last or (key is not None and key not in group.need_keys):
            continue
        if group_complete_state(sd, marks, group)["ready"]:
            return group.day
    return None
