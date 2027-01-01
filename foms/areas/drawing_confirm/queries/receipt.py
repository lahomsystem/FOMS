"""주문 이벤트 줄을 만든다. 저장(commit)은 부른 쪽이 한다."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from models import OrderEvent


def add_order_event(db: Session, order_id: int, kind: str, payload: dict[str, Any], user_id: int) -> None:
    """주문 이벤트 한 줄을 더한다."""
    db.add(OrderEvent(order_id=order_id, event_type=kind, payload=payload, created_by_user_id=user_id))
