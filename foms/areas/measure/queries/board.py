"""실측 현황 한 화면에 올릴 주문을 DB 에서 고른다."""

from __future__ import annotations

import datetime
from collections.abc import Iterable

from sqlalchemy.orm import load_only, selectinload

from foms.areas.measure.queries.scope import (
    apply_measurement_dashboard_order_scope,
    measurement_schedule_on_dates,
    only_mine,
)
from foms.areas.measure.schemas.look import Look
from foms.services.common.partner_order_filter import partner_order_clause
from foms.services.erp_dashboard_search import erp_measurement_main_search_predicate
from foms.services.erp_display import _ensure_dict
from models import Order, OrderScheduleDate

#: 끝난 주문을 며칠 전 것까지 보여 줄지.
RECENT_DAYS = 60

#: 날짜 칸을 셀 때 읽는 칸.
PANEL_COLUMNS = (
    Order.id, Order.measurement_date, Order.structured_data,
    Order.is_self_measurement, Order.is_erp_order, Order.status,
    Order.is_regional,
    Order.measurement_completed, Order.regional_sales_order_upload,
    Order.regional_blueprint_sent, Order.regional_order_upload,
)


def _erp_order_search_filter(query, q):
    """고객·담당자·주소 + ERP Beta structured_data blob (전화 제외)."""
    if not q or not q.strip():
        return query
    term = f'%{q.strip()}%'
    return query.filter(erp_measurement_main_search_predicate(term))


def recent_orders(db, look: Look, days: int = RECENT_DAYS):
    """최근 ``days`` 일 안에 움직인 주문 가운데 이 사람이 찾는 것."""
    query = db.query(Order).filter(Order.dashboard_active_filter(days=days))
    if look.partner_org:
        query = query.filter(partner_order_clause(look.partner_org))
    query = _erp_order_search_filter(query, look.filters.search_q)
    return apply_measurement_dashboard_order_scope(query)


def list_days(look: Look) -> int:
    """목록은 고른 기간의 첫날까지 본다. 60일로 자르면 지난 기간의 끝난 주문이 빠진다."""
    if not (look.filters.use_range and look.filters.date_from):
        return RECENT_DAYS
    first = datetime.datetime.strptime(look.filters.date_from, '%Y-%m-%d').date()
    return max(RECENT_DAYS, (look.today - first).days + 1)


def on_chosen_days(query, look: Look):
    """고른 날이나 기간에 실측 일정이 있는 주문만 남긴다."""
    filters = look.filters
    if filters.use_range or filters.use_single_day:
        query = query.join(OrderScheduleDate, Order.id == OrderScheduleDate.order_id)
        query = query.filter(OrderScheduleDate.kind == 'measurement')
        if filters.use_range:
            query = query.filter(OrderScheduleDate.date >= filters.date_from, OrderScheduleDate.date <= filters.date_to)
        else:
            query = query.filter(OrderScheduleDate.date == filters.selected_date)
        # 한 주문에 일정이 여럿이면 같은 줄이 겹쳐 나온다.
        query = query.distinct()
    return only_mine(query, look.user, look.mine)


def panel_orders(base_query, current_user, mine_filter_active, first_day: str, last_day: str) -> list:
    """일정표에 ``first_day`` 부터 ``last_day`` 사이 실측이 있는 주문."""
    query = base_query.join(OrderScheduleDate, Order.id == OrderScheduleDate.order_id)
    query = query.filter(
        OrderScheduleDate.kind == 'measurement',
        OrderScheduleDate.date >= first_day,
        OrderScheduleDate.date <= last_day,
    ).distinct()
    orders = (
        only_mine(query, current_user, mine_filter_active)
        .options(load_only(*PANEL_COLUMNS), selectinload(Order.schedule_dates))
        .order_by(Order.id.desc())
        .all()
    )
    for order in orders:
        order.structured_data = _ensure_dict(order.structured_data)  # type: ignore[assignment]
    return orders


def linked_order(db, order_id: int, partner_org: str):
    """주소에 적힌 주문 한 건. 지운 주문과 다른 협력사 것은 없는 것으로 본다."""
    return (
        db.query(Order)
        .filter(Order.id == order_id, Order.active_filter(), partner_order_clause(partner_org))
        .options(selectinload(Order.schedule_dates))
        .first()
    )


def measurement_days_of(db, order_ids: Iterable[int], first_day: str, last_day: str, partner_org: str) -> list:
    """주문들의 (주문 번호, 실측 날짜). 한 번에 읽는다."""
    query = db.query(OrderScheduleDate.order_id, OrderScheduleDate.date)
    if partner_org:
        query = query.join(Order, Order.id == OrderScheduleDate.order_id).filter(partner_order_clause(partner_org))
    return query.filter(
        OrderScheduleDate.order_id.in_(list(order_ids)),
        OrderScheduleDate.kind == 'measurement',
        OrderScheduleDate.date >= first_day,
        OrderScheduleDate.date <= last_day,
    ).all()


def orders_on_days(db, days: list[str], limit: int) -> list:
    """``days`` 가운데 하루라도 실측이 있는 주문. 날짜로 좁힌 뒤에 ``limit`` 으로 자른다."""
    query = apply_measurement_dashboard_order_scope(db.query(Order).filter(Order.active_filter()))
    return (
        query.filter(measurement_schedule_on_dates(days))
        .options(selectinload(Order.schedule_dates))
        .order_by(Order.id.desc())
        .limit(limit)
        .all()
    )
