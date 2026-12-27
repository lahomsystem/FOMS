"""시공 일정 줄을 읽는다."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from foms.areas.ship_assign.service.item_workers import ORDER_WORKERS_KEY
from models import Order, OrderScheduleDate

#: 주문 시공자 칸 — 주문 자료를 통째로 싣지 않고 이 칸만 읽는다.
_WORKERS = Order.structured_data["shipment"][ORDER_WORKERS_KEY]


def _construction_rows(db: Session, *conds: Any) -> list[Any]:
    return (
        db.query(Order.id, OrderScheduleDate.date, _WORKERS)
        .join(OrderScheduleDate, OrderScheduleDate.order_id == Order.id)
        .filter(Order.active_filter(), Order.is_erp_order.is_(True),
                OrderScheduleDate.kind == "construction", *conds)
        .all()
    )


def construction_rows_on(db: Session, days: list[str]) -> list[Any]:
    """그 날들에 잡힌, 살아 있는 ERP 주문의 시공 일정 줄 ``(주문 번호, 날짜, 시공자 칸)``."""
    return _construction_rows(db, OrderScheduleDate.date.in_(days))


def construction_rows_between(db: Session, start: str, end: str) -> list[Any]:
    """``start`` 부터 ``end`` 까지(양끝 포함) 잡힌 시공 일정 줄 ``(주문 번호, 날짜, 시공자 칸)``."""
    return _construction_rows(db, OrderScheduleDate.date >= start, OrderScheduleDate.date <= end)
