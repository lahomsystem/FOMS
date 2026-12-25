"""출고 칸을 고칠 주문을 읽는다."""

from __future__ import annotations

from typing import Any

from models import Order


def find_active_order(db: Any, order_id: int) -> Order | None:
    """지우지 않은 주문."""
    return db.query(Order).filter(Order.id == order_id, Order.active_filter()).first()


def find_order(db: Any, order_id: int) -> Order | None:
    """주문. 지운 것도 준다."""
    return db.get(Order, order_id)
