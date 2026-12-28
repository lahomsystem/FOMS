"""태블릿 옆 창에 보일 주문을 DB 에서 읽는다."""

from __future__ import annotations

from typing import Any

from models import Order


def read_active_order(db: Any, order_id: int) -> Order | None:
    """지우지 않은 ERP 주문. 없으면 None."""
    return db.query(Order).filter(
        Order.id == order_id, Order.active_filter(), Order.is_erp_order.is_(True)
    ).first()
