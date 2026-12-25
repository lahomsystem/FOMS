"""출고 지도에 올릴 주문을 DB 에서 찾는다."""

from __future__ import annotations

from typing import Any

from sqlalchemy import or_

from foms.areas.site_map.schemas.ship_marks import SHIP_MAP_MAX
from foms.services.shipment_dashboard_helpers import shipment_as_visit_condition, shipment_dashboard_order_scope
from models import Order, OrderScheduleDate


def _query_day_orders(db: Any, date_filter: str | None, marks: dict[int, tuple[int, bool]]) -> list:
    query = db.query(Order).filter(Order.active_filter())
    if marks:
        return query.filter(Order.id.in_(list(marks))).all()
    if not date_filter:
        return []
    return (
        query.filter(shipment_dashboard_order_scope())
        .join(OrderScheduleDate, Order.id == OrderScheduleDate.order_id)
        .filter(OrderScheduleDate.date == date_filter)
        .filter(or_(
            shipment_as_visit_condition(OrderScheduleDate.kind),
            OrderScheduleDate.kind == "construction",
        ))
        .distinct(Order.id).order_by(Order.id.desc()).limit(SHIP_MAP_MAX).all()
    )
