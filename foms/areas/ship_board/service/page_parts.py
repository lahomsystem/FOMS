"""출고 일정판의 작은 판단(검색한 날 고르기 · 날짜 묶음 · 쉬는 사람 이름)."""

import datetime

from flask import request
from sqlalchemy import or_

from foms.areas.ship_assign.service.order_days import shipment_as_visit_condition
from foms.services.erp_dashboard_search import (
    SHIPMENT_SEARCH_FOCUS_SCHEDULE_HALF_RANGE_DAYS,
)
from foms.services.feature_flags import (
    is_mobile_v2_shell,
    resolve_shell_variant_cached,
    wants_mobile_width_surfaces,
)
from foms.services.shipment.remake_board import kind_condition as remake_kind_condition
from models import Order, OrderScheduleDate


def _ship_phone_v2_on(current_user) -> bool:
    """폰 출고 새 화면(설계서 2026-12-03-mobile-shipment-my-schedule §6 ③ — 하루 출고표)을 그릴 요청인가.

    모바일 셸 · 폰 폭 표면일 때만. 폰 [저장]이 표만 받는 요청(``ship_pc_table=1``)은 새 화면을 그리지 않는다
    (그림 · 검색 날짜 고르기가 PC 표와 같게).
    """
    if request.args.get('ship_pc_table') == '1':
        return False
    uid = getattr(current_user, 'id', None) if current_user else None
    return (is_mobile_v2_shell(resolve_shell_variant_cached(uid)) and wants_mobile_width_surfaces())


def _panel_off_names(worker_settings: list, panel_dates: list) -> dict:
    """왼쪽 '날짜별 시공' 줄에 붙일 받은 휴무 이름 ``{날짜: [이름, ...]}``(시안 2026-12-17-installer-dayoff 369 · 372줄)."""
    wanted = {str(item.get('date')) for item in panel_dates or [] if isinstance(item, dict)}
    out: dict = {}
    for worker in worker_settings or []:
        for day in worker.get('off_dates') or []:
            if str(day) in wanted and worker.get('name'):
                out.setdefault(str(day), []).append(worker['name'])
    return out


def _date_span(start: str, end: str) -> list[str]:
    """'YYYY-MM-DD' 두 날짜 사이(양 끝 포함) 날짜 목록. 형식이 틀리면 빈 목록."""
    try:
        d0 = datetime.date.fromisoformat(start)
        d1 = datetime.date.fromisoformat(end)
    except (TypeError, ValueError):
        return []
    return [(d0 + datetime.timedelta(days=i)).isoformat() for i in range((d1 - d0).days + 1)]


def _pick_shipment_search_focus_date(scoped_orders_query, today_kst):
    """
    검색어가 있을 때 14일 패널 밖의 시공·AS 방문 일정도 포함해 포커스 날짜를 고른다.

    Args:
        scoped_orders_query: active_filter + 검색 + _shipment_dashboard_order_scope()까지 적용된 쿼리.
        today_kst: 오늘(KST) 기준 datetime.

    Returns:
        'YYYY-MM-DD' 또는 매칭 일정이 없으면 None.
    """

    half = SHIPMENT_SEARCH_FOCUS_SCHEDULE_HALF_RANGE_DAYS
    past = (today_kst - datetime.timedelta(days=half)).strftime('%Y-%m-%d')
    future = (today_kst + datetime.timedelta(days=half)).strftime('%Y-%m-%d')
    q = scoped_orders_query.join(OrderScheduleDate, Order.id == OrderScheduleDate.order_id).filter(
        or_(
            shipment_as_visit_condition(OrderScheduleDate.kind),
            OrderScheduleDate.kind == 'construction',
            remake_kind_condition(OrderScheduleDate.kind),  # 재시공 재방문(스위치 꺼지면 거짓)
        ),
        OrderScheduleDate.date >= past,
        OrderScheduleDate.date <= future,
    ).with_entities(OrderScheduleDate.date).distinct()
    rows = q.all()
    dates = sorted({str(r[0]) for r in rows if r and r[0]})
    if not dates:
        return None
    # get_today_kst()는 datetime.date를 반환하므로 .date() 호출 없이 그대로 비교한다.
    today_d = today_kst
    future_or_today = [
        d for d in dates
        if datetime.datetime.strptime(d, '%Y-%m-%d').date() >= today_d
    ]
    past_only = [
        d for d in dates
        if datetime.datetime.strptime(d, '%Y-%m-%d').date() < today_d
    ]
    if future_or_today:
        return min(future_or_today)
    return max(past_only)


def _elsewhere_text(entries: list | None) -> str:
    """묶음 머리 "1건은 ○○ 묶음에"(제품별 시공자 답 5 · §8.7) — 하루치 출고표 묶음의 ``elsewhere`` 자료를 글로."""
    parts = []
    for e in entries or []:
        where = e.get('name') or ('별도 시공' if e.get('separate') else '시공자 없음')
        parts.append(f"{e.get('count', 0)}건은 {where} 묶음에")
    return ' · '.join(parts)
