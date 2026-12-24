"""공제를 적을 주문과 사람을 찾고, 한 일을 기록 줄로 남긴다."""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, scoped_session

from foms.core.order_doc import lock_order_row
from models import Order, OrderEvent, SecurityLog, User

__all__ = ["active_user", "add_event", "add_security_line", "lock_active_order"]


def lock_active_order(db: Session | scoped_session, order_id: int) -> Order | None:
    """주문을 잠그고 읽는다. 없거나 지웠거나 초안이면 None 이다.

    잠금은 저장하거나 되돌릴 때까지 남는다. 먼저 읽고 나중에 잠그면 그 사이 저장된 내용이 사라진다.
    """
    order = lock_order_row(db, order_id)
    if order is None:
        return None
    active = select(Order.id).where(Order.id == order_id, Order.active_filter())
    return order if db.scalar(active) is not None else None


def active_user(db: Session | scoped_session, user_id: int) -> User | None:
    """지금 일하는 직원. 없는 번호이거나 쓰지 않는 계정이면 None 이다."""
    return db.scalars(select(User).where(User.id == user_id, User.is_active.is_(True))).first()


def add_event(
    db: Session | scoped_session,
    *,
    order_id: int,
    event_type: str,
    payload: dict[str, Any],
    actor_id: int,
) -> None:
    """주문의 지난 일에 한 줄을 더한다."""
    db.add(
        OrderEvent(
            order_id=order_id, event_type=event_type, payload=payload, created_by_user_id=actor_id
        )
    )


def add_security_line(db: Session | scoped_session, actor_id: int, message: str) -> None:
    """보안 기록에 한 줄을 더한다. 공제와 함께 저장되고, 저장이 안 되면 함께 사라진다."""
    db.add(SecurityLog(user_id=actor_id, message=message))
