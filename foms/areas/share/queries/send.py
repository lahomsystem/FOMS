"""공유 링크를 보낼 때 읽는 주문."""

from __future__ import annotations

from typing import Any, Optional

from models import Order


def active_order(db: Any, order_id: int) -> Optional[Order]:
    """지우지 않은 주문 하나. 없으면 ``None``."""
    return db.query(Order).filter(Order.id == order_id, Order.active_filter()).one_or_none()
