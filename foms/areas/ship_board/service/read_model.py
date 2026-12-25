"""출고 일정판 위쪽 14일 집계와 화면에 넘길 묶음을 셈한다."""

from __future__ import annotations

import datetime
import logging
from collections.abc import Iterator
from typing import Any

from foms.areas.ship_assign.service.item_workers import day_item_names, row_names
from foms.areas.ship_assign.service.order_days import (
    _normalize_worker_name,
    extract_all_construction_dates,
    extract_as_visit_dates,
    is_sales_delivery_order,
    order_spec_units,
    visible_items_for_dates,
)
from foms.areas.ship_assign.service.separate_install import judge_order, names_sd
from foms.services.orders.as_late_day import split_late_as_days
from foms.services.orders.schedule_row_kind import (
    SHIPMENT_OPEN_STAGE_CODES,
    as_hides_main_flow,
    is_as_status,
    row_kind,
)
from foms.services.shipment.remake_board import remake_visit_dates

logger = logging.getLogger("foms.services.shipment_read_model")


def shipment_kind_days(order, cons, visits):
    """출고 화면의 (시공일, AS 방문일) — 시공을 마친 뒤 AS 로 다시 가는 시공일은 AS 방문일로 옮긴다.

    영업/택배 전달 건은 AS 줄로 안 뜨므로 옮기지 않는다. 날짜 단추 · 표 줄 종류가 같이 쓴다.
    """
    if is_sales_delivery_order(order):
        return set(cons), set(visits)
    return split_late_as_days(order, cons, visits, SHIPMENT_OPEN_STAGE_CODES)


def as_row_days(order, panel_days):
    """이 주문이 출고 표에 AS 줄로 그려지는 날(패널 창 안) — 날짜 단추 'AS n' · 생산 첫 화면 'AS' 묶음 방문 줄(revisit_rows)이 같이 쓴다.

    표와 같은 판정이다 — 그날 줄은 시공일 ∪ AS 방문일에서 뜨고(``extract_dashboard_target_dates``),
    종류는 ``attach_shipment_row_kinds`` 처럼 ``row_kind(..., stages=SHIPMENT_OPEN_STAGE_CODES)`` 로 정한다.
    날짜 글은 표가 고른 날과 견주는 그대로(문자열) 맞춘다.
    """
    cons = {str(d) for d in extract_all_construction_dates(order)} & panel_days
    if is_sales_delivery_order(order):
        return []  # 영업/택배 전달 건은 출고 표에 AS 줄로 안 뜬다 — 날짜 단추 수도 같이 뺀다
    visits = {str(d) for d in extract_as_visit_dates(order)} & panel_days
    cons, visits = shipment_kind_days(order, cons, visits)
    return [day for day in cons | visits
            if row_kind(order, on_construction_date=day in cons, on_as_visit_date=day in visits,
                        stages=SHIPMENT_OPEN_STAGE_CODES).is_as]


def compute_shipment_panel_aggregates(panel_orders, range_start, range_end, worker_name_map, separate_map=None):
    """출고 패널의 날짜별 집계 — 시공 건수 · AS 줄 수 · 별도 시공 수 · 배정된 시공자 · 나갈 자수.

    답은 부르는 쪽이 캐시에 담는다. 이미 읽은 주문과 일정 줄만 써서 쿼리를 더하지 않는다.

    Args:
        panel_orders: 14일 창 패널 주문 객체 리스트.
        range_start, range_end: 패널 날짜 창(date).
        worker_name_map: 정규화 작업자명 -> 설정 dict.
        separate_map: 별도 시공 상자 지도(``separate_install.separate_map``). 넘기면 그날 줄마다 별도 시공을 가른다:
            별도 줄은 시공 건수 대신 ``separate_counts`` 로 세고 자수 · 인원에 넣지 않는다, 같이 든 주문은 우리 품목 자수만.
            빈 지도여도 지방 상차(저절로)는 가른다. None 이면 별도 시공을 가르지 않는다.
            출고 화면과 프리랜서 달력(``calendar_company_load``)은 지도를 넘긴다.

    Returns:
        {"construction_counts": {...}, "as_visit_counts": {...}, "separate_counts": {...},
         "assigned_workers_by_date": {...}, "spec_units_by_date": {...}}. ``as_visit_counts`` = 그날 출고 표에 AS 줄로
        그려지는 주문 수(날짜 단추 "10 · AS 3"). ``separate_counts`` = 그날 '별도 시공' 묶음 줄 수("11 · AS 5 · 별도 3").
    """
    construction: dict[str, int] = {}
    as_visits: dict[str, int] = {}
    separate: dict[str, int] = {}
    workers: dict[str, set[str]] = {}
    units: dict[str, float] = {}
    window = (range_start, range_end)
    panel_days = {day.isoformat() for day in _days_between(range_start, range_end)}
    for order in panel_orders:
        if is_as_status(order):
            for day in as_row_days(order, panel_days):
                _add_one(as_visits, day)
        # 본 흐름이 닫힌 AS 주문의 시공일 줄은 AS 줄이라 세지 않는다. 아직 만들기 전이거나 본 흐름이 열려 있으면
        # (도면 · 컨펌 · 생산 · 시공) 남은 시공으로 센다 — 생산 첫 화면이 세는 단계와 같다.
        if as_hides_main_flow(order, SHIPMENT_OPEN_STAGE_CODES):
            continue
        views = _count_construction_rows(order, window, separate_map, construction, separate)
        _add_crew_and_units(order, window, views, worker_name_map, workers, units)
    return {
        "construction_counts": construction,
        "as_visit_counts": as_visits,
        "separate_counts": separate,
        "assigned_workers_by_date": {day: sorted(names) for day, names in workers.items()},
        "spec_units_by_date": units,
    }


def _days_between(start: datetime.date, end: datetime.date) -> Iterator[datetime.date]:
    """시작일부터 끝 날까지(끝 날도 넣어) 하루씩."""
    for offset in range((end - start).days + 1):
        yield start + datetime.timedelta(days=offset)


def _add_one(counts: dict[str, int], day: str) -> None:
    """그날 수를 하나 늘린다."""
    counts[day] = counts.get(day, 0) + 1


def _panel_day(date_value: Any, window: tuple, order: Any, counting: str) -> str | None:
    """시공일 글을 집계 열쇠('YYYY-MM-DD')로 바꾼다. 날짜로 못 읽거나 패널 창 밖이면 None.

    못 읽은 날짜는 건너뛰되, 잘못 든 자료를 찾을 수 있게 무엇을 세다가(``counting``) 만났는지 기록에 남긴다.
    """
    try:
        day = datetime.datetime.strptime(date_value, '%Y-%m-%d').date()
    except (TypeError, ValueError):
        logger.debug("shipment panel agg(%s): malformed construction date %r (order_id=%s)",
                     counting, date_value, getattr(order, "id", None))
        return None
    start, end = window
    return day.strftime('%Y-%m-%d') if start <= day <= end else None


def _count_construction_rows(order: Any, window: tuple, separate_map: Any,
                             construction: dict[str, int], separate: dict[str, int]) -> dict[str, Any]:
    """주문 하나의 시공 줄을 날마다 시공 건수나 별도 시공 수에 더한다.

    Returns:
        ``{날: 그날 별도 시공 판정}`` — 인원 · 자수를 셀 때 다시 쓴다(창 안의 시공일만).
    """
    views: dict[str, Any] = {}
    cons_days = set(extract_all_construction_dates(order))
    # AS 로 다시 가는 날은 'AS n' 으로만 센다(as_row_days). 인원 · 자수는 그대로 뺀다 — 그날 일을 더 받지 않게.
    as_again = cons_days - shipment_kind_days(order, cons_days, ())[0]
    # 재시공 재방문 날도 그날 표에 시공 줄로 뜨니 건수에 센다(스위치가 꺼지면 빈 집합). 시공일과 겹치면 한 번만.
    for date_value in cons_days | remake_visit_dates(order):
        key = _panel_day(date_value, window, order, "cc")
        if key is None:
            continue
        if date_value not in cons_days:   # 재방문만 있는 날 — 별도 시공 판정은 시공일 줄만 가른다
            _add_one(construction, key)
            continue
        view = views[key] = _separate_view(order, key, separate_map)
        if date_value not in as_again:
            _add_one(separate if _is_separate_row(view) else construction, key)
    return views


def _add_crew_and_units(order: Any, window: tuple, views: dict[str, Any], worker_name_map: Any,
                        workers: dict[str, set[str]], units: dict[str, float]) -> None:
    """주문 하나의 시공일마다 배정된 시공자와 나갈 자수를 더한다."""
    for date_value in extract_all_construction_dates(order):
        key = _panel_day(date_value, window, order, "workers")
        # 별도 줄은 우리 시공팀이 안 간다(지방 상차 줄의 우리 이름도 인원에 안 센다). 자수도 안 뺀다.
        if key is None or _is_separate_row(views.get(key)):
            continue
        view = views.get(key)
        # 남은 인원에서 빼는 사람 = 그날 품목에 든 설정 시공자(품목마다 날이 다르면 그날 안 가는 사람은 빼지 않는다).
        # 품목 칸이 없는 주문은 주문 목록 그대로다.
        names = {_normalize_worker_name(name) for name in day_worker_names(order, key, view)}
        known = {name for name in names if name and name in worker_name_map}
        if known:
            workers.setdefault(key, set()).update(known)
        # 그날 자수 = 그날 실제 출고되는 품목만(항목별 시공일 기준). 시공 건수는 주문 단위라 품목으로 거르지 않는다.
        # 같이 든 주문은 '별도 시공' 표시 품목 자수를 뺀다(우리 것만).
        units[key] = units.get(key, 0.0) + our_spec_units(order, key, view)


def _is_separate_row(view: Any) -> bool:
    """별도 시공 줄인가 — 출고 건수에 들지 않는다. 판정이 없으면 아니다."""
    return view is not None and not view.counted


def _separate_view(order, day, separate_map):
    """그날 별도 시공 판정 — 지도를 안 넘기면 None(판정 없음 = 지금 그대로)."""
    if separate_map is None:
        return None
    return judge_order(order, day, separate_map, as_row=False)  # 시공일 줄 = 시공 줄(본 시공자 이름으로 가른다)


def day_worker_names(order, day, view):
    """그날 품목에 든 시공자 이름(제품별 시공자 §6.2) — 판정이 있으면 그 줄 이름, 없으면 그날 품목을 여기서 읽는다(쿼리 0).

    Args:
        order: 주문(이미 읽은 칸만).
        day: 'YYYY-MM-DD'.
        view: 그날 판정(``SeparateView``) 또는 None.

    Returns:
        이름 목록(글자 그대로).
    """
    if view is not None and view.names is not None:
        return list(view.names)
    # 시공일 줄만 부른다 — AS 를 받은 주문은 본 시공자 칸으로 읽는다.
    sd = names_sd(getattr(order, 'structured_data', None), False, day)  # 다시 시공하는 새 시공일이면 지금 시공자 칸
    return row_names(sd, day_item_names(sd, visible_items_for_dates(order, day), None))


def our_spec_units(order, day, view):
    """그날 남은 자수에서 빼는 자수 — 그날 품목 자수(``order_spec_units``)에서 별도 몫을 뺀다(별도 줄 = 0).

    Args:
        order: 주문(이미 읽은 칸만).
        day: 'YYYY-MM-DD'.
        view: 그날 판정(``SeparateView``) 또는 None(판정 없음 — 그날 품목 자수 그대로).

    Returns:
        자수(float, 0 아래로 안 내려간다).
    """
    total = order_spec_units(order, target_date=day)
    if view is None:
        return total
    if not view.counted:
        return 0.0
    return max(total - view.separate_units, 0.0)


def compute_shipment_derived_template_payloads(
    range_start,
    range_end,
    holiday_dates,
    construction_counts,
    selected_date,
    worker_settings,
    assigned_workers_by_date,
    spec_units_by_date,
    as_visit_counts=None,
    separate_counts=None,
):
    """집계(``compute_shipment_panel_aggregates``)로 날짜 단추와 남은 자수 · 인원 칸을 만든다.

    답은 부르는 쪽이 캐시에 담는다.

    Returns:
        {"construction_panel_dates": [...], "remaining_panel_dates": [...]} — 둘 다 창의 하루에 한 칸씩.
    """
    construction_panel_dates = []
    remaining_panel_dates = []
    for day in _days_between(range_start, range_end):
        date_str = day.strftime('%Y-%m-%d')
        marks = {
            'is_weekend': day.weekday() >= 5,
            'is_holiday': date_str in holiday_dates,
            'is_selected': date_str == selected_date,
        }
        construction_panel_dates.append({
            'date': date_str,
            'count': construction_counts.get(date_str, 0),
            # AS 줄 수 · 별도 시공 줄 수. 둘 다 0 이면 단추에 숫자 하나만 보인다.
            'as_count': (as_visit_counts or {}).get(date_str, 0),
            'separate_count': (separate_counts or {}).get(date_str, 0),
            'weekday': day.weekday(),
            **marks,
        })
        remaining_panel_dates.append(_remaining_panel_date(
            date_str, marks, worker_settings,
            assigned_workers_by_date.get(date_str, set()), spec_units_by_date.get(date_str, 0.0)))
    return {
        "construction_panel_dates": construction_panel_dates,
        "remaining_panel_dates": remaining_panel_dates,
    }


def _remaining_panel_date(date_str: str, marks: dict[str, bool], worker_settings: Any,
                          assigned_names: Any, used_capacity: float) -> dict[str, Any]:
    """그날 남은 자수와 인원 칸 — 쉬는 시공자를 뺀 자수 · 인원에서 이미 잡힌 만큼을 뺀다."""
    available_workers = [w for w in worker_settings if date_str not in (w.get('off_dates') or [])]
    base_capacity = sum((w.get('capacity') or 0) for w in available_workers)
    assigned_count = sum(1 for w in available_workers if _normalize_worker_name(w.get('name')) in assigned_names)
    remaining_workers = max(len(available_workers) - assigned_count, 0)
    remaining_capacity = max(base_capacity - used_capacity, 0)
    return {
        'date': date_str,
        'remaining_capacity': round(remaining_capacity, 1),
        'remaining_workers': remaining_workers,
        'total_capacity': round(base_capacity, 1),
        'total_workers': len(available_workers),
        'used_capacity': round(used_capacity, 1),
        'assigned_workers': assigned_count,
        **marks,
        'alert_capacity': remaining_capacity <= 40,
        'alert_workers': remaining_workers <= 3,
    }
