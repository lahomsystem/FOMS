"""설치 시공비 — 주문 ``structured_data`` → 줄 만들기 입력 :class:`OrderIn`(``lines.py`` 에서 떼어 냄).

바깥에서는 계속 ``foms.services.installer_pay.lines`` 에서 불러 쓴다(거기서 다시 내보낸다).
순수 함수만 둔다(DB · Flask 없음).
"""
from __future__ import annotations

from typing import Any, Callable, Iterable, Mapping, Optional

from foms.services.installer_pay.as_cases import as_cases_from_structured
from foms.services.installer_pay.line_types import ItemIn, OrderIn
from foms.services.installer_pay.names import norm_name
from foms.services.installer_pay.remake_lines import remake_item_keys, remake_visits_from
from foms.services.orders.as_done_visits import done_visits
from foms.services.orders.construction_dates import split_date_text
from foms.services.orders.item_construction_done import item_lines, order_construction_dates
from foms.services.shipment.item_workers import clean_names, day_item_names, order_names, stored_map
from foms.services.shipment_dashboard_helpers import is_sales_delivery_sd
from foms.services.shipment.main_installers import has_main, main_applies, main_names, main_view

__all__ = ["as_workers_changed", "item_height_mm", "item_width_mm", "main_workers_of", "order_from_structured"]


def _worker_keys(raw: Any) -> frozenset[str]:
    return frozenset(norm_name(n) for n in clean_names(raw))


def _item_map_keys(raw: Any) -> Optional[dict[str, frozenset[str]]]:
    if not isinstance(raw, dict) or not raw:
        return None
    return {str(uid): _worker_keys(names) for uid, names in raw.items()}


def as_workers_changed(structured_data: Any) -> bool:
    """AS 접수가 비우기 전 시공자(``as_lifecycle.cycles[].pre_register``)와 지금 시공자 칸이 다른가.

    본 시공을 한 사람은 처음 시공자 칸을 비운 회차의 '전' 값이다(``as_cycle_service`` 접수 · 접수 취소가 남기는 모양).
    주문 칸 이름 묶음이 다르거나, 품목마다 나눈 지도가 달라졌으면 참이다(이름 견주기는 출고 화면 규칙).
    """
    sd = structured_data if isinstance(structured_data, dict) else {}
    lifecycle = sd.get("as_lifecycle") if isinstance(sd.get("as_lifecycle"), dict) else {}
    cycles = lifecycle.get("cycles") if isinstance(lifecycle.get("cycles"), list) else []
    for cycle in cycles:
        prior = cycle.get("pre_register") if isinstance(cycle, dict) else None
        if not isinstance(prior, dict) or not isinstance(prior.get("construction_workers"), dict):
            continue
        before = _worker_keys(prior["construction_workers"].get("before"))
        if not before:
            continue
        if before != frozenset(norm_name(n) for n in order_names(sd)):
            return True
        items_before = prior.get("item_workers")
        before_map = _item_map_keys(items_before.get("before")) if isinstance(items_before, dict) else None
        return before_map is not None and before_map != _item_map_keys(stored_map(sd))
    return False


def _height_value(raw: Any) -> Optional[int]:
    """규격 높이 칸 하나 → mm 정수. 숫자(또는 숫자만 적힌 글, 천 단위 쉼표 허용)만 읽고 그 밖은 없음."""
    if isinstance(raw, bool):
        return None
    if isinstance(raw, (int, float)):
        value = float(raw)
    else:
        text = str(raw or "").strip().replace(",", "")
        try:
            value = float(text) if text else 0.0
        except ValueError:
            return None
    return int(round(value)) if value > 0 and value == value and value != float("inf") else None


def item_height_mm(item: Any) -> Optional[int]:
    """품목 규격 높이(mm) — ``spec_rows[]`` 의 ``spec_height``(없으면 ``h``) 가운데 가장 큰 값, 줄에서 못 읽으면 품목 ``spec_height``.

    빈칸 · 숫자가 아닌 글만 있으면 없음(``None``) — 그러면 분류는 이름 규칙 그대로 간다.
    """
    if not isinstance(item, dict):
        return None
    rows = item.get("spec_rows") if isinstance(item.get("spec_rows"), list) else []
    values = [_height_value(r.get("spec_height") if r.get("spec_height") not in (None, "") else r.get("h"))
              for r in rows if isinstance(r, dict)]
    found = [v for v in values if v is not None]
    if found:
        return max(found)
    return _height_value(item.get("spec_height"))


def item_width_mm(item: Any) -> Optional[int]:
    """품목 규격 가로(mm) — 크기별 값(:mod:`sized`)이 쓴다. 하나로 읽힐 때만 값을 낸다.

    ``spec_rows[]`` 의 ``spec_width``(없으면 ``w``)를 읽어, 적힌 칸이 모두 숫자이고 값이 하나뿐이면 그 값이다. 적힌 칸에
    숫자가 아닌 글('사진참조' · '1710 + 4060')이 있거나 값이 둘 이상이면 없음(확인 필요로 간다). 규격 줄에 적힌 것이
    없으면 품목 ``spec_width`` 를 쓴다.
    """
    if not isinstance(item, dict):
        return None
    rows = item.get("spec_rows") if isinstance(item.get("spec_rows"), list) else []
    raws = [r.get("spec_width") if r.get("spec_width") not in (None, "") else r.get("w")
            for r in rows if isinstance(r, dict)]
    written = [r for r in raws if str(r if r is not None else "").strip()]
    if not written:
        return _height_value(item.get("spec_width"))
    values = {_height_value(r) for r in written}
    if None in values or len(values) != 1:
        return None
    return values.pop()


def main_workers_of(sd: Any, live: list[dict], sep_map: Mapping[str, str]) -> Callable[[dict], tuple[list[str], bool]]:
    """품목 → ``(본 시공 줄 이름, 주문 칸을 물려받았는가)`` — :func:`order_from_structured` 의 ``workers_of``.

    본 시공 줄 이름은 본 시공자 칸이다. 다만 품목 첫 시공일이 그 칸을 적은 AS 접수 날 뒤면(강제 단계 변경으로 다시 시공)
    지금 시공자 칸을 읽는다(``main_applies``). 품목 시공자는 살아 있는 품목 전체(``live``)를 한 번에 읽는다.
    """
    raw = sd.get("items") if isinstance(sd.get("items"), list) else []
    first_day = {id(raw[line.index]): min((d for d in line.dates if d), default=None) for line in item_lines(sd)}
    main = main_view(sd)
    views = {True: main}   # 열쇠 = 본 시공자 칸을 쓰는가. 다시 시공한 품목이 있을 때만 지금 칸으로도 읽는다.
    if main is not sd and not all(main_applies(sd, d) for d in first_day.values()):
        views[False] = sd
    picked = {key: ({id(it): n for it, n in zip(live, day_item_names(view, live, dict(sep_map)))}, stored_map(view) is None)
              for key, view in views.items()}

    def _of(item: dict) -> tuple[list[str], bool]:
        names, from_order = picked[True if len(picked) == 1 else main_applies(sd, first_day.get(id(item)))]
        return names.get(id(item), []), from_order
    return _of


def order_from_structured(order_id: int, structured_data: Any, *, status: str = "",
                          units_of: Callable[[dict], Any],
                          workers_of: Callable[[dict], tuple[Iterable[str], bool]],
                          regional_days: Iterable[str] = (),
                          as_workers: Iterable[str] = (),
                          scheduled_date: Any = None) -> OrderIn:
    """주문 ``structured_data`` 를 :class:`OrderIn` 으로(취소 품목 빼기 · 날짜 물려받기는 ``item_lines`` 그대로).

    Args:
        units_of: 품목 사전 → 자수(부르는 쪽이 ``item_spec_w300_value`` 를 넘긴다).
        workers_of: 품목 사전 → ``(시공자 이름들, 주문 칸을 물려받았는가)``(부르는 쪽이 ``item_workers`` 로 읽어 넘긴다).
        scheduled_date: ``order.scheduled_date``. 품목 · 주문 칸 날이 모두 비면 출고 화면처럼 이 날을 쓰고
            그 줄에 ``date_fallback`` 표시를 붙인다(``shipment_dashboard_helpers._get_order_construction_date``).
    """
    sd = structured_data if isinstance(structured_data, dict) else {}
    raw = sd.get("items") if isinstance(sd.get("items"), list) else []
    order_dates = tuple(order_construction_dates(sd))
    fallback = () if order_dates else tuple(split_date_text(scheduled_date))
    items: list[ItemIn] = []
    for line in item_lines(sd):
        item = raw[line.index]
        workers, from_order = workers_of(item)
        dates = tuple(sorted(set(d for d in line.dates if d)))
        items.append(ItemIn(ref=line.ref, uid=line.uid, name=line.name, dates=dates or tuple(sorted(set(fallback))),
                            units=units_of(item), workers=tuple(workers or ()),
                            workers_from_order=bool(from_order), done=line.is_done,
                            date_fallback=not dates and bool(fallback), height_mm=item_height_mm(item),
                            width_mm=item_width_mm(item)))
    schedule = sd.get("schedule") if isinstance(sd.get("schedule"), dict) else {}
    as_visit = schedule.get("as_visit") if isinstance(schedule.get("as_visit"), dict) else {}
    # 영업 전달 AS 는 영업이 물건만 전하니 시공비 AS 줄을 만들지 않는다(출고 화면 AS 줄 빼기와 같은 판정, 12-16 사장님).
    as_date = None if is_sales_delivery_sd(sd) else (str(as_visit.get("date") or "").strip()[:10] or None)
    main = has_main(sd)   # 본 시공자 칸이 있으면 본 시공 줄은 그 이름이라 '시공자 바뀜'을 올리지 않는다(옛 주문만 지금 규칙)
    changed = False if main else as_workers_changed(sd)
    # 본 시공자 칸이 없어도 AS 접수가 시공자 칸을 안 비웠으면(완료 전 접수 등) 지금 칸이 곧 본 시공자다 — 시공 잘못 0원을
    # 가릴 때 쓴다. 칸이 바뀐 옛 주문만 누가 본 시공을 했는지 몰라 비운다.
    return OrderIn(order_id=order_id, items=tuple(items), status=str(status or ""),
                   regional_days=frozenset(regional_days or ()), as_visit_date=as_date,
                   as_workers=tuple(as_workers or ()), order_dates=order_dates or fallback,
                   workers_changed=changed,
                   main_workers=() if changed else tuple(main_names(sd)),
                   as_cases=as_cases_from_structured(sd, str(status or "")), as_done=done_visits(sd),
                   remake_visits=remake_visits_from(sd, order_dates or fallback), remake_items=remake_item_keys(sd))
