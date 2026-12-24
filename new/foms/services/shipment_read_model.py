"""ERP 출고 대시보드 read-model (Batch 3 shipment 구조-추출, 동작 보존).

`erp_shipment_dashboard()`의 panel aggregates(14일 창 시공 건수/배정 작업자/스펙 단위)
compute slice를 분리한다. cache 키·fingerprint·get_or_compute는 라우트가 유지하고,
이 모듈은 캐시 미스 시 동일 결과를 산출한다(lambda 위임).

flat 모듈(shipment_dashboard_helpers 등 관행, subpackage __init__ 순환 회피).
"""
from __future__ import annotations

import datetime
import logging

from foms.services.orders.as_late_day import split_late_as_days
from foms.services.orders.schedule_row_kind import (
    SHIPMENT_OPEN_STAGE_CODES,
    as_hides_main_flow,
    is_as_status,
    row_kind,
)
from foms.services.shipment.item_workers import day_item_names, row_names
from foms.services.shipment.remake_board import remake_visit_dates
from foms.services.shipment.separate_install import judge_order, names_sd
from foms.services.shipment_dashboard_helpers import (
    extract_all_construction_dates,
    extract_as_visit_dates,
    is_sales_delivery_order,
    _normalize_worker_name,
    order_spec_units,
    visible_items_for_dates,
)

logger = logging.getLogger(__name__)


def shipment_kind_days(order, cons, visits):
    """출고 화면의 (시공일, AS 방문일) — 시공을 마친 뒤 AS 로 다시 가는 시공일은 AS 방문일로 옮긴다(사장님 2026-12-23).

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
        return []  # 영업/택배 전달 건은 출고 표에 AS 줄로 안 뜬다(사장님 2026-12-16) — 날짜 단추 수도 같이 뺀다
    visits = {str(d) for d in extract_as_visit_dates(order)} & panel_days
    cons, visits = shipment_kind_days(order, cons, visits)
    return [day for day in cons | visits
            if row_kind(order, on_construction_date=day in cons, on_as_visit_date=day in visits,
                        stages=SHIPMENT_OPEN_STAGE_CODES).is_as]


def compute_shipment_panel_aggregates(panel_orders, range_start, range_end, worker_name_map, separate_map=None):
    """출고 패널 집계(시공 건수/AS 줄 수/별도 시공 수/배정 작업자/스펙 단위) (구 _compute_shipment_panel_aggregates).

    Batch 3: 라우트 캐시 슬라이스 compute closure를 read-model로 분리(동작 보존).
    cache 키·fingerprint·get_or_compute는 라우트가 유지한다.

    Args:
        panel_orders: 14일 창 패널 주문 객체 리스트.
        range_start, range_end: 패널 날짜 창(date).
        worker_name_map: 정규화 작업자명 -> 설정 dict.
        separate_map: 별도 시공 상자 지도(``separate_install.separate_map``). 넘기면 그날 줄마다 별도 시공을 가른다
            (설계서 2026-12-03-separate-install-count §7 1 · 3 · 4번 줄): 별도 줄은 시공 건수 대신 ``separate_counts`` 로 세고
            자수 · 인원에 넣지 않는다, 같이 든 주문은 우리 품목 자수만. 빈 지도여도 지방 상차(저절로)는 가른다.
            None 이면 지금과 같은 결과(별도 판정 없음). 출고 화면과 프리랜서 달력(``calendar_company_load``)은 지도를 넘긴다.

    Returns:
        {"construction_counts": {...}, "as_visit_counts": {...}, "separate_counts": {...},
         "assigned_workers_by_date": {...}, "spec_units_by_date": {...}}. ``as_visit_counts`` = 그날 출고 표에 AS 줄로
        그려지는 주문 수(날짜 단추 "10 · AS 3" — 사장님 2026-12-01). ``separate_counts`` = 그날 '별도 시공' 묶음 줄 수
        ("11 · AS 5 · 별도 3"). 이미 읽은 주문 · 일정 줄만 써서 쿼리를 더하지 않는다.
    """
    cc = {}
    ac = {}
    sc = {}
    aw = {}
    su = {}
    panel_days = {(range_start + datetime.timedelta(days=i)).isoformat()
                  for i in range((range_end - range_start).days + 1)}
    for order in panel_orders:
        if is_as_status(order):
            for day in as_row_days(order, panel_days):
                ac[day] = ac.get(day, 0) + 1
        # 본 흐름이 닫힌 AS 주문의 시공일 줄은 AS 줄이라 세지 않는다. 아직 만들기 전이거나 본 흐름이 열려 있으면
        # (도면 · 컨펌 · 생산 · 시공) 남은 시공으로 센다 — 생산 첫 화면이 세는 단계와 같다(사장님 2026-12-01 "출고도 세기").
        if as_hides_main_flow(order, SHIPMENT_OPEN_STAGE_CODES):
            continue

        # 그날 별도 시공 판정(쿼리 0 — 이미 읽은 칸만). 별도 줄은 건수 · 자수 · 인원 밖, 같이 든 주문은 별도 품목 자수를 뺀다.
        views = {}
        cons_days = set(extract_all_construction_dates(order))
        # AS 로 다시 가는 날은 'AS n' 으로만 센다(위 as_row_days). 인원 · 자수는 아래 반복에서 그대로 뺀다 — 그날 일을 더 받지 않게.
        as_again = cons_days - shipment_kind_days(order, cons_days, ())[0]
        # 재시공 재방문 날도 그날 표에 시공 줄로 뜨니 건수에 센다(스위치 꺼지면 빈 집합 = 지금과 같음). 시공일과 겹치면 한 번만.
        for date_value in cons_days | remake_visit_dates(order):
            try:
                d = datetime.datetime.strptime(date_value, '%Y-%m-%d').date()
            except Exception:
                # 데이터 오염 진단(에러 숨김 금지). 집계/화면은 기존대로 건너뛴다.
                logger.debug("shipment panel agg(cc): malformed construction date %r (order_id=%s)", date_value, getattr(order, "id", None))
                continue
            if d < range_start or d > range_end:
                continue
            key = d.strftime('%Y-%m-%d')
            if date_value not in cons_days:   # 재방문만 있는 날 — 별도 시공 판정은 시공일 줄만 가른다
                cc[key] = cc.get(key, 0) + 1
                continue
            view = views[key] = _separate_view(order, key, separate_map)
            if date_value in as_again:
                continue
            if view is not None and not view.counted:
                sc[key] = sc.get(key, 0) + 1
                continue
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
            view = views.get(key)
            if view is not None and not view.counted:
                # 별도 줄 — 우리 시공팀이 안 간다(지방 상차 줄의 우리 이름도 인원에 안 센다). 자수도 안 뺀다.
                continue

            # 남은 인원에서 빼는 사람 = 그날 품목에 든 설정 시공자(제품별 시공자 §6.2 — 품목마다 날이 다르면 그날 안 가는 사람은
            # 빼지 않는다). 품목 칸이 없는 주문은 주문 목록 그대로다.
            for w in day_worker_names(order, key, view):
                name_key = _normalize_worker_name(w)
                if not name_key:
                    continue
                if name_key in worker_name_map:
                    aw.setdefault(key, set()).add(name_key)

            # 그날 자수 = 그날 실제 출고되는 품목만(항목별 시공일 기준). 건수(cc)는
            # 주문 단위이므로 필터하지 않는다. 같이 든 주문은 '별도 시공' 표시 품목 자수를 뺀다(우리 것만).
            su[key] = su.get(key, 0.0) + our_spec_units(order, key, view)
    return {
        "construction_counts": cc,
        "as_visit_counts": ac,
        "separate_counts": sc,
        "assigned_workers_by_date": {k: sorted(list(v)) for k, v in aw.items()},
        "spec_units_by_date": su,
    }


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
    # 시공일 줄만 부른다 — AS 를 받은 주문은 본 시공자 칸으로 읽는다(설계서 2026-12-15-as-main-installer-and-as-pay §2.3).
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
    """출고 패널 파생 stat 카드(시공 건수 패널 + 잔여 용량/작업자 패널) (구 closure).

    Batch 3: 라우트 캐시 슬라이스 compute closure를 read-model로 분리(동작 보존).
    cache 키·fingerprint·get_or_compute는 라우트가 유지한다. aggregates 결과
    (construction_counts/assigned_workers_by_date/spec_units_by_date/as_visit_counts/separate_counts)를 입력으로 받는다.

    Returns:
        {"construction_panel_dates": [...], "remaining_panel_dates": [...]}. 날짜 칸의 ``as_count`` 는
        그날 AS 줄 수(0 이면 단추는 지금처럼 숫자 하나), ``separate_count`` 는 그날 별도 시공 줄 수
        (0 이면 지금 모양 그대로 — 설계서 2026-12-03-separate-install-count §8.1).
    """
    as_visit_counts = as_visit_counts or {}
    separate_counts = separate_counts or {}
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
            'separate_count': separate_counts.get(date_str, 0),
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
