"""달력에 올릴 주문을 읽는다."""

from __future__ import annotations

from sqlalchemy import and_, or_
from sqlalchemy.orm import defer

from foms.areas.order_rules.service.status_constants import STATUS
from models import Order, OrderScheduleDate


def _filter_status(query, status_filter):
    """상태를 골랐으면 그 상태만 본다. 접수에는 보류도 함께 든다."""
    if not (status_filter and status_filter in STATUS):
        return query
    if status_filter == "RECEIVED":
        return query.filter(Order.status.in_(["RECEIVED", "ON_HOLD"]))
    return query.filter(Order.status == status_filter)


def _filter_dates(query, date_range):
    """기간 안에 날짜가 하나라도 걸리는 주문만 본다."""
    if date_range is None:
        return query
    start_date, end_date = date_range
    query = query.outerjoin(OrderScheduleDate, Order.id == OrderScheduleDate.order_id)
    return query.filter(
        or_(
            Order.received_date.between(start_date, end_date),
            Order.as_received_date.between(start_date, end_date),
            Order.as_completed_date.between(start_date, end_date),
            Order.completion_date.between(start_date, end_date),
            and_(
                OrderScheduleDate.id.isnot(None),
                OrderScheduleDate.date.between(start_date, end_date),
            ),
        )
    ).distinct()


def load_calendar_orders(db, *, status_filter, date_range, limit: int) -> list:
    """지운 것을 뺀 주문을 새 번호부터 ``limit`` 건까지 읽는다."""
    query = db.query(Order).filter(Order.active_filter()).options(
        defer(Order.raw_order_text),
        defer(Order.regional_memo),
        defer(Order.address_hash),
        defer(Order.lat),
        defer(Order.lng),
        defer(Order.geocode_status),
    )
    query = _filter_dates(_filter_status(query, status_filter), date_range)
    return query.order_by(Order.id.desc()).limit(limit).all()
