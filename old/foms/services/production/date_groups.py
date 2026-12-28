"""한 현장 날짜 나눠 시공 — 생산 탭의 날짜 묶음과 날짜 완료 표시(설계서 2026-12-17-split-date-production §2 · §3 · §13).

한 주문 안에서 시공일이 다른 제품이 있으면 생산 탭에서만 **같은 날 시공하는 제품끼리 한 묶음**으로 나눠 보이고, 묶음마다
따로 완료한다. 영업 · 출고 · 돈에서는 지금처럼 주문 한 건이다.

**순수 계산 · 쿼리 0.** 쓰기 함수(:func:`write_date_done` · :func:`clear_date_done`)도 부르는 쪽이 넘긴 ``structured_data`` 사본
(``copy.deepcopy``)만 바꾼다. 주문에 다시 넣고 ``flag_modified`` 하는 일은 부르는 쪽(``execute_order_mutation`` 콜백 안)이 한다.

묶음 정하기(§2):

* 대상 제품 = 취소 안 된 제품(:func:`~foms.services.orders.item_construction_done.item_lines`) 가운데 "도면 없음"이 아닌 것.
* 제품의 묶음 날 = 그 제품의 **첫** 시공일. 날이 비면 주문 시공일을 물려받는다. 날을 끝내 모르는 제품은 묶음에 넣지 않는다.
* 서로 다른 묶음 날이 둘 이상이고 확정 도면이 한 장 이상이며 마지막 날이 아닌 묶음마다 제 도면이 한 장 이상 이어져 있으면
  "날짜 나눔 주문"이다. 아니면 :func:`date_groups` 가 빈 목록이고,
  모든 화면 · 판정이 지금 길 그대로 간다. 스위치(``FOMS_PRODUCTION_DATE_SPLIT_ENABLED``)를 끄면 늘 빈 목록이다.
* 묶음에 보이는 도면(``keys``) = 그 묶음 제품에 이어진 도면 + 어느 묶음 제품에도 안 이어진 도면(모든 날 줄에 보인다).
* 묶음 완료에 드는 도면(``need_keys``) = 그 묶음 제품에 이어진 도면. 안 이어진 도면은 **마지막 날 묶음**에서만 따진다(§13-2).

날짜 완료 표시(§3): ``structured_data.production.date_done = {"YYYY-MM-DD": {at, by, by_name, uids, keys, source, batch}}``.
지금 그 날 묶음의 제품 ⊆ 저장 ``uids`` 이고 완료에 드는 도면 ⊆ 저장 ``keys`` 일 때만 살아 있다(새 도면 · 새 제품이 들어오면 저절로
풀린다). 그 날 묶음이 없어졌으면 읽을 때 무시한다.
"""

from __future__ import annotations

import datetime
from dataclasses import dataclass
from typing import Any, Iterable, Optional

from foms.services.drawing_confirm_cleanup import resolve_final_drawing_files
from foms.services.feature_flags import is_production_date_split_enabled
from foms.services.orders.drawing_confirm_partial import file_item_uids
from foms.services.orders.item_construction_done import item_lines
from foms.services.orders.item_no_drawing import is_no_drawing
from foms.services.production.part_progress import complete_state
from foms.services.production.factory_marks import DATE_DONE_KEY, clear_date_done  # 지우기는 아래층 한 곳(단계 바꾸기도 쓴다)
from foms.services.production.ship_dates import SHIP_BUILD, ship_dates

__all__ = [
    "DATE_DONE_KEY",
    "SOURCE_AUTO",
    "SOURCE_BUTTON",
    "SOURCE_FINAL",
    "DateGroup",
    "clear_date_done",
    "date_done_entry",
    "date_done_map",
    "date_groups",
    "group_complete_state",
    "group_files",
    "group_for_day",
    "groups_for_kind",
    "is_date_split",
    "key_day",
    "order_date_groups",
    "ready_day",
    "remaining_groups",
    "row_finish",
    "split_day_items",
    "split_groups",
    "write_date_done",
]

#: 표시를 쓴 길 — 사람이 단추로 · 밤 자동 넘김 · 마지막 완료가 남은 날을 같이 씀.
SOURCE_BUTTON = "button"
SOURCE_AUTO = "auto"
SOURCE_FINAL = "final"


@dataclass(frozen=True)
class DateGroup:
    """같은 날 시공하는 제품 묶음 하나(읽기 전용).

    Attributes:
        day: 묶음 날(``YYYY-MM-DD``).
        uids: 묶음 제품 참조(uid, 없으면 ``idx:<위치>``) — 배열 순서.
        keys: 이 날 줄에 보이는 도면 key — 묶음 제품 도면 + 안 이어진 도면, 도면 번호 순.
        names: 묶음 제품 이름 — 배열 순서.
        need_keys: 이 묶음을 완료하려면 끝나야 하는 도면 key — 묶음 제품 도면(마지막 날 묶음만 안 이어진 도면도), 도면 번호 순.
        last: 날 순으로 마지막 묶음인가.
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
    """묶음 날 → 그 날 제품 줄(배열 순서). 취소 · "도면 없음" · 날을 모르는 제품은 빠진다."""
    raw = sd.get("items") if isinstance(sd.get("items"), list) else []
    by_day: dict[str, list[Any]] = {}
    for line in item_lines(sd):
        item = raw[line.index] if 0 <= line.index < len(raw) else None
        if is_no_drawing(item) or not line.dates:
            continue
        by_day.setdefault(line.dates[0], []).append(line)
    return by_day


def date_groups(sd: Any) -> list[DateGroup]:
    """날짜 묶음 목록(날 순) — 날짜 나눔 주문이 아니면 빈 목록(지금 길 그대로).

    Args:
        sd: 주문 ``structured_data``(읽기만).

    Returns:
        :class:`DateGroup` 목록. 스위치가 꺼졌거나 · 묶음 날이 하나 이하이거나 · 확정 도면이 0장이거나 · 앞 날 묶음 가운데
        제 도면(``need_keys``)이 0장인 묶음이 있으면 ``[]``.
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
    # 도면마다 닿는 날들 — 묶음 제품에 하나도 안 닿으면 '안 이어진 도면'(빈 집합)
    file_days = [(entry["key"], {day_of_ref[u] for u in file_item_uids(sd, entry) if u in day_of_ref}) for entry in files]
    out: list[DateGroup] = []
    for pos, day in enumerate(days):
        last = pos == len(days) - 1
        own = tuple(key for key, touched in file_days if day in touched)
        if not last and not own:
            # 앞 날 묶음에 제 도면이 한 장도 없으면 그 날 완료가 처음부터 '다 됨'이라 공장이 하는 중에도 표시가 써진다 —
            # 나눔 주문으로 보지 않고 지금 길 그대로 간다(모든 화면 · 판정이 이 함수 하나를 거친다).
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
    """출고일 종류까지 본 날짜 묶음 — 시공일에 놓인 주문만 나눈다(지방 상차일 주문은 상차일 하루라 한 덩어리 = 빈 목록).

    사장님 규칙 "지방은 무조건 상차일 기준". 생산 화면 줄(``ship_kind``) · 날짜 완료 API · 밤 넘김 · [제작 완료] 곁일이
    모두 이 판정 하나를 쓴다(:func:`split_groups` · :func:`order_date_groups` 가 감싼다).
    """
    return date_groups(sd) if ship_kind == SHIP_BUILD else []


def split_groups(sd: Any, *, regional: Any, loading_date: Any) -> list[DateGroup]:
    """주문 칸(``Order.is_regional`` · ``Order.shipping_scheduled_date``)을 이미 읽은 쪽의 :func:`groups_for_kind`. 쿼리 0."""
    groups = date_groups(sd)
    if not groups:
        return []
    ship = ship_dates(sd, regional=bool(regional), loading_date=loading_date, partner_org_id=None, stage_code=None)
    return groups if ship and ship[0][1] == SHIP_BUILD else []


def order_date_groups(order: Any, sd: Any = None) -> list[DateGroup]:
    """``Order`` 한 건의 :func:`split_groups` — ``sd`` 를 주면 그 사본으로 묶는다(주문 칸은 지방 · 상차일만 읽는다)."""
    return split_groups(_sd(order.structured_data if sd is None else sd),
                        regional=getattr(order, "is_regional", False),
                        loading_date=getattr(order, "shipping_scheduled_date", None))


def split_day_items(order: Any, sd: Any) -> dict[str, list[Any]]:
    """도면이 이어졌는지와 상관없이 날짜가 갈리는 주문의 묶음 날 → 제품 줄. 스위치가 꺼졌거나 날이 하나거나 상차일 주문이면 ``{}``.

    :func:`date_groups` 는 도면이 이어진 뒤에야 나누므로, 도면을 제품에 이어 주는 쪽(전달 창 제품 고르기)은 이 함수로 본다.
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
    """날짜 나눔 주문인가(:func:`date_groups` 가 비어 있지 않다)."""
    return bool(date_groups(sd))


def group_for_day(sd: Any, day: str, *, groups: Optional[list[DateGroup]] = None) -> Optional[DateGroup]:
    """그 날 묶음(없으면 None). ``groups`` 를 주면 다시 계산하지 않는다."""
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
    """그 날 완료 표시가 **살아 있으면** 그 항목, 아니면 None(묶음이 없어졌거나 · 새 제품 · 새 도면이 들어와 풀림)."""
    group = group_for_day(sd, day, groups=groups)
    if group is None:
        return None
    entry = _done_table(sd).get(day)
    return entry if _alive(group, entry) else None


def date_done_map(sd: Any, *, groups: Optional[list[DateGroup]] = None) -> dict[str, Optional[dict[str, Any]]]:
    """지금 묶음 날마다 살아 있는 표시(없으면 None) — 날 순. 나눔 주문이 아니면 빈 dict."""
    groups = date_groups(sd) if groups is None else groups
    table = _done_table(sd)
    return {g.day: (table.get(g.day) if _alive(g, table.get(g.day)) else None) for g in groups}


def remaining_groups(sd: Any, *, groups: Optional[list[DateGroup]] = None) -> list[DateGroup]:
    """아직 완료 표시가 살아 있지 않은 묶음들(날 순)."""
    done = date_done_map(sd, groups=groups)
    return [g for g in (date_groups(sd) if groups is None else groups) if done.get(g.day) is None]


def write_date_done(sd: dict[str, Any], group: DateGroup, user: Any, *, source: str = SOURCE_BUTTON,
                    batch: Optional[str] = None, at_iso: Optional[str] = None) -> dict[str, Any]:
    """그 날 완료 표시를 ``sd``(부르는 쪽 deepcopy)에 쓴다 — 그때 묶음 제품 · 완료에 드는 도면 · 때 · 누른 사람.

    Args:
        sd: 부르는 쪽이 ``copy.deepcopy`` 한 ``structured_data``(제자리에서 바뀐다).
        group: 그 날 묶음(:func:`date_groups` 결과).
        user: 누른 사람(밤 자동 넘김은 None).
        source: :data:`SOURCE_BUTTON` · :data:`SOURCE_AUTO` · :data:`SOURCE_FINAL`.
        batch: 밤 자동 넘김 이름(``advance-YYYY-MM-DD``) — 되돌리기 도구가 이 이름으로 찾는다.
        at_iso: 때(UTC iso). 안 주면 지금.

    Returns:
        쓴 항목.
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
    """그 묶음을 완료할 수 있는지 — :func:`~foms.services.production.part_progress.complete_state` 를 묶음 장(``need_keys``)으로.

    카드를 안 쓴 주문은 공정 칸이 주문에 하나뿐이라 지금 주문 규칙 그대로다(§13-3).
    """
    return complete_state(sd, marks, keys=group.need_keys)


def group_files(row: Any, files: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """도면 카드 판이 그 줄에 놓을 도면 — 날짜 묶음 사본(``row['date_group']``)이면 그 날 줄에 보이는 도면만, 아니면 받은 그대로.

    ``row['date_group']`` 은 :class:`DateGroup` 이거나 ``keys`` 를 가진 dict 다(생산 탭이 장마다 만드는 줄 사본).
    """
    group = row.get("date_group") if isinstance(row, dict) else None
    if group is None:
        return files
    keys = group.get("keys") if isinstance(group, dict) else getattr(group, "keys", None)
    wanted = {str(k) for k in keys or ()}
    return [entry for entry in files if str(entry.get("key") or "") in wanted]


def row_finish(row: Any, finish: Optional[dict[str, Any]]) -> dict[str, Any]:
    """카드에 실을 ``{finish, group_day}`` — 날짜 완료 단추(``finish['date']``)는 그 날 묶음 줄의 카드에만 둔다.

    ``row['date_group']`` 은 날짜 묶음 줄 사본(:func:`group_files` 와 같은 모양). 나눔 줄이 아니거나 · 단추가 날짜 완료가
    아니면(주문 통째 · 공장 완료) 받은 그대로다. ``group_day`` 는 화면이 30초 받아 오기 때도 같은 판정을 하도록 카드에 싣는 날이다.
    """
    group = row.get("date_group") if isinstance(row, dict) else None
    day = str((group.get("day") if isinstance(group, dict) else getattr(group, "day", None)) or "") if group is not None else ""
    if finish and finish.get("date") and day and finish.get("date") != day:
        finish = None
    return {"finish": finish, "group_day": day}


def key_day(sd: Any, key: str, *, groups: Optional[list[DateGroup]] = None) -> Optional[str]:
    """도면 ``key`` 가 보이는 가장 이른 묶음 날 — 나눔 주문이 아니거나 그 도면이 어느 묶음에도 없으면 None(지금 값을 쓴다)."""
    for group in date_groups(sd) if groups is None else groups:
        if key in group.keys:
            return group.day
    return None


def ready_day(sd: Any, marks: Iterable[Any], key: Optional[str] = None, *,
              groups: Optional[list[DateGroup]] = None) -> Optional[str]:
    """아직 완료 표시가 없는 **앞 날** 묶음 가운데 지금 완료할 수 있는 가장 이른 날(설계서 §8-2 — 도면 카드 "12/16 제품 제작 완료할까요?").

    마지막 날 묶음은 보지 않는다(주문 통째 [제작 완료] 길 그대로). ``key`` 를 주면 그 도면이 완료에 드는(``need_keys``) 묶음만 본다.
    나눔 주문이 아니면 None. 쿼리 0. ``groups`` 는 부르는 쪽이 지방 상차일까지 본 묶음(:func:`order_date_groups`).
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
