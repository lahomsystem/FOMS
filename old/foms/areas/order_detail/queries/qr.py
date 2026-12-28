"""주문 상세로 가는 QR 그림을 만든다 — DB 를 읽는 곳."""

from __future__ import annotations

from typing import Any

from models import Order


def order_exists(db: Any, order_id: int) -> bool:
    """그 번호의 주문이 있는가."""
    return bool(db.query(Order.id).filter(Order.id == order_id).first())
