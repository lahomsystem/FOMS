"""ERP 출고 대시보드 read-model (Batch 3 shipment 구조-추출, 동작 보존).

`erp_shipment_dashboard()`의 panel aggregates(14일 창 시공 건수/배정 작업자/스펙 단위)
compute slice를 분리한다. cache 키·fingerprint·get_or_compute는 라우트가 유지하고,
이 모듈은 캐시 미스 시 동일 결과를 산출한다(lambda 위임).

flat 모듈(shipment_dashboard_helpers 등 관행, subpackage __init__ 순환 회피).
"""
from __future__ import annotations

import datetime
import logging

from foms.services.orders.schedule_row_kind import (
    SHIPMENT_OPEN_STAGE_CODES,
    as_hides_main_flow,
    is_as_status,
    row_kind,
)
from foms.services.shipment_dashboard_helpers import (
    extract_all_construction_dates,
    extract_as_visit_dates,
    _normalize_worker_name,
    order_spec_units,
)

logger = logging.getLogger(__name__)


def _as_row_days(order, panel_days):
    """이 주문이 출고 표에 AS 줄로 그려지는 날(패널 창 안).

    표와 같은 판정이다 — 그날 줄은 시공일 ∪ AS 방문일에서 뜨고(``extract_dashboard_target_dates``),
    종류는 ``attach_shipment_row_kinds`` 처럼 ``row_kind(..., stages=SHIPMENT_OPEN_STAGE_CODES)`` 로 정한다.
    날짜 글은 표가 고른 날과 견주는 그대로(문자열) 맞춘다.
    """
    cons = {str(d) for d in extract_all_construction_dates(order)} & panel_days
    visits = {str(d) for d in extract_as_visit_dates(order)} & panel_days
    return [day for day in cons | visits
            if row_kind(order, on_construction_date=day in cons, on_as_visit_date=day in visits,
                        stages=SHIPMENT_OPEN_STAGE_CODES).is_as]


def compute_shipment_panel_aggregates(panel_orders, range_start, range_end, worker_name_map):
    """출고 패널 집계(시공 건수/AS 줄 수/배정 작업자/스펙 단위) (구 _compute_shipment_panel_aggregates).

    Batch 3: 라우트 캐시 슬라이스 compute closure를 read-model로 분리(동작 보존).
    cache 키·fingerprint·get_or_compute는 라우트가 유지한다.

    Args:
        panel_orders: 14일 창 패널 주문 객체 리스트.
        range_start, range_end: 패널 날짜 창(date).
        worker_name_map: 정규화 작업자명 -> 설정 dict.

    Returns:
        {"construction_counts": {...}, "as_visit_counts": {...}, "assigned_workers_by_date": {...},
         "spec_units_by_date": {...}}. ``as_visit_counts`` = 그날 출고 표에 AS 줄로 그려지는 주문 수
        (날짜 단추 "10 · AS 3" — 사장님 2026-12-01). 이미 읽은 주문 · 일정 줄만 써서 쿼리를 더하지 않는다.
    """
    cc = {}
    ac = {}
    aw = {}
    su = {}
    panel_days = {(range_start + datetime.timedelta(days=i)).isoformat()
                  for i in range((range_end - range_start).days + 1)}
    for order in panel_orders:
        if is_as_status(order):
            for day in _as_row_days(order, panel_days):
                ac[day] = ac.get(day, 0) + 1
        # 본 흐름이 닫힌 AS 주문의 시공일 줄은 AS 줄이라 세지 않는다. 아직 만들기 전이거나 본 흐름이 열려 있으면
        # (도면 · 컨펌 · 생산 · 시공) 남은 시공으로 센다 — 생산 첫 화면이 세는 단계와 같다(사장님 2026-12-01 "출고도 세기").
        if as_hides_main_flow(order, SHIPMENT_OPEN_STAGE_CODES):
            continue

        for date_value in extract_all_construction_dates(order):
            try:
                d = datetime.datetime.strptime(date_value, '%Y-%m-%d').date()
            except Exception:
                # 데이터 오염 진단(에러 숨김 금지). 집계/화면은 기존대로 건너뛴다.
                logger.debug("shipment panel agg(cc): malformed construction date %r (order_id=%s)", date_value, getattr(order, "id", None))
                continue
            if d < range_start or d > range_end:
                continue
            key = d.strftime('%Y-%m-%d')
            cc[key] = cc.get(key, 0) + 1

        all_construction_dates = extract_all_construction_dates(order)
        for date_value in all_construction_dates:
            try:
                d = datetime.datetime.strptime(date_value, '%Y-%m-%d').date()
            except Exception:
                # 데이터 오염 진단(에러 숨김 금지). 작업자/스펙 집계는 기존대로 건너뛴다.
                logger.debug("shipment panel agg(workers): malformed construction date %r (order_id=%s)", date_value, getattr(order, "id", None))
                continue
            if d < range_start or d > range_end:
                continue
            key = d.strftime('%Y-%m-%d')

            shipment = {}
            if order.structured_data and isinstance(order.structured_data, dict):  # type: ignore
                shipment = (order.structured_data.get('shipment') or {})
            workers = shipment.get('construction_workers') or []
            for w in workers:
                name_key = _normalize_worker_name(w)
                if not name_key:
                    continue
                if name_key in worker_name_map:
                    aw.setdefault(key, set()).add(name_key)

            # 그날 자수 = 그날 실제 출고되는 품목만(항목별 시공일 기준). 건수(cc)는
            # 주문 단위이므로 필터하지 않는다.
            su[key] = su.get(key, 0.0) + order_spec_units(order, target_date=key)
    return {
        "construction_counts": cc,
        "as_visit_counts": ac,
        "assigned_workers_by_date": {k: sorted(list(v)) for k, v in aw.items()},
        "spec_units_by_date": su,
    }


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
):
    """출고 패널 파생 stat 카드(시공 건수 패널 + 잔여 용량/작업자 패널) (구 closure).

    Batch 3: 라우트 캐시 슬라이스 compute closure를 read-model로 분리(동작 보존).
    cache 키·fingerprint·get_or_compute는 라우트가 유지한다. aggregates 결과
    (construction_counts/assigned_workers_by_date/spec_units_by_date/as_visit_counts)를 입력으로 받는다.

    Returns:
        {"construction_panel_dates": [...], "remaining_panel_dates": [...]}. 날짜 칸의 ``as_count`` 는
        그날 AS 줄 수(0 이면 단추는 지금처럼 숫자 하나).
    """
    as_visit_counts = as_visit_counts or {}
    construction_panel_dates = []
    current = range_start
    while current <= range_end:
        date_str = current.strftime('%Y-%m-%d')
        is_weekend = current.weekday() >= 5
        is_holiday = date_str in holiday_dates
        construction_panel_dates.append({
            'date': date_str,
            'count': construction_counts.get(date_str, 0),
            'as_count': as_visit_counts.get(date_str, 0),
            'weekday': current.weekday(),
            'is_weekend': is_weekend,
            'is_holiday': is_holiday,
            'is_selected': date_str == selected_date
        })
        current += datetime.timedelta(days=1)

    remaining_panel_dates = []
    current = range_start
    while current <= range_end:
        date_str = current.strftime('%Y-%m-%d')
        is_weekend = current.weekday() >= 5
        is_holiday = date_str in holiday_dates
        available_workers = []
        for w in worker_settings:
            if date_str in (w.get('off_dates') or []):
                continue
            available_workers.append(w)
        base_worker_count = len(available_workers)
        base_capacity = sum((w.get('capacity') or 0) for w in available_workers)
        assigned_names = assigned_workers_by_date.get(date_str, set())
        assigned_count = 0
        for w in available_workers:
            if _normalize_worker_name(w.get('name')) in assigned_names:
                assigned_count += 1
        remaining_workers = max(base_worker_count - assigned_count, 0)
        used_capacity = spec_units_by_date.get(date_str, 0.0)
        remaining_capacity = max(base_capacity - used_capacity, 0)
        remaining_panel_dates.append({
            'date': date_str,
            'remaining_capacity': round(remaining_capacity, 1),
            'remaining_workers': remaining_workers,
            'total_capacity': round(base_capacity, 1),
            'total_workers': base_worker_count,
            'used_capacity': round(used_capacity, 1),
            'assigned_workers': assigned_count,
            'is_weekend': is_weekend,
            'is_holiday': is_holiday,
            'is_selected': date_str == selected_date,
            'alert_capacity': remaining_capacity <= 40,
            'alert_workers': remaining_workers <= 3
        })
        current += datetime.timedelta(days=1)
    return {
        "construction_panel_dates": construction_panel_dates,
        "remaining_panel_dates": remaining_panel_dates,
    }
