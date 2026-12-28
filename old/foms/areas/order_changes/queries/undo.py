"""되돌릴 일과 바뀐 칸, 되돌려 넣을 직원을 DB 에서 읽는다."""

from __future__ import annotations

from typing import Any, Optional

from models import OrderEvent, OrderFieldChange, User


def find_event(db: Any, order_id: int, event_id: int) -> Optional[OrderEvent]:
    """그 주문에 있었던 일 하나를 번호로 찾는다."""
    return db.query(OrderEvent).filter(
        OrderEvent.id == event_id,
        OrderEvent.order_id == order_id
    ).first()


def find_field_change(db: Any, order_id: int, change_id: int) -> Optional[OrderFieldChange]:
    """그 주문에서 바뀐 칸 하나를 번호로 찾는다."""
    return db.query(OrderFieldChange).filter(
        OrderFieldChange.id == change_id,
        OrderFieldChange.order_id == order_id,
    ).first()


def working_users_by_names(db: Any, names: list[str]) -> list[User]:
    """이름으로 지금 쓰는 직원 계정을 한 번에 읽는다."""
    if not names:
        return []
    return db.query(User).filter(User.name.in_(names), User.is_active == True).all()  # perf-ok: 한 번에 묶어 읽는다


def working_users_by_ids(db: Any, user_ids: list[int]) -> list[User]:
    """번호로 지금 쓰는 직원 계정을 한 번에 읽는다."""
    if not user_ids:
        return []
    return db.query(User).filter(User.id.in_(user_ids), User.is_active == True).all()  # perf-ok: 한 번에 묶어 읽는다
