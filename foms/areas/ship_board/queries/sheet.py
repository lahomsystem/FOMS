"""출고 옆 창에 보일 주문 하나를 DB 에서 읽는다."""

from __future__ import annotations

from models import Order


def active_order(db, order_id: int) -> Order | None:
    """지우지 않은 주문 하나. 없거나 볼 수 없으면 None."""
    return db.query(Order).filter(Order.id == order_id, Order.active_filter()).first()
