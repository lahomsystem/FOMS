"""주문에 있었던 일과 바뀐 칸을 DB 에서 읽는다."""

from __future__ import annotations

from collections.abc import Collection
from typing import Any, Optional

from models import Order, OrderEvent, OrderFieldChange, User


def find_order(db: Any, order_id: int) -> Optional[Order]:
    """번호로 주문을 찾는다."""
    return db.query(Order).filter(Order.id == order_id).first()


def find_user(db: Any, user_id: Optional[int]) -> Optional[User]:
    """번호로 직원을 찾는다."""
    return db.query(User).filter(User.id == user_id).first()


def recent_order_events(db: Any, order_id: int, event_types: list[str], limit: int) -> list[OrderEvent]:
    """주문에 있었던 일을 최근 것부터 읽는다. 종류를 주면 그 종류만 읽는다."""
    query = db.query(OrderEvent).filter(OrderEvent.order_id == order_id)
    if event_types:
        query = query.filter(OrderEvent.event_type.in_(event_types))
    return query.order_by(OrderEvent.created_at.desc()).limit(limit).all()


def latest_events_of_order(db: Any, order_id: int, actor_user_id: Optional[int], limit: int) -> list[OrderEvent]:
    """주문에 있었던 일을 최근 것부터 읽는다. 직원 번호를 주면 그 직원이 한 일만 읽는다."""
    query = db.query(OrderEvent).filter(OrderEvent.order_id == order_id)
    if actor_user_id is not None:
        query = query.filter(OrderEvent.created_by_user_id == actor_user_id)
    return query.order_by(OrderEvent.created_at.desc()).limit(limit).all()


def latest_events_by_user(db: Any, user_id: Optional[int], limit: int) -> list[OrderEvent]:
    """한 직원이 여러 주문에서 한 일을 최근 것부터 읽는다."""
    return db.query(OrderEvent).filter(
        OrderEvent.created_by_user_id == user_id
    ).order_by(OrderEvent.created_at.desc()).limit(limit).all()


def orders_by_ids(db: Any, order_ids: set[int]) -> list[Order]:
    """번호로 주문 여럿을 한 번에 읽는다."""
    if not order_ids:
        return []
    return db.query(Order).filter(Order.id.in_(order_ids)).all()  # perf-ok: 한 번에 묶어 읽는다


def users_by_ids(db: Any, user_ids: Collection[int]) -> list[User]:
    """번호로 직원 여럿을 한 번에 읽는다."""
    if not user_ids:
        return []
    return db.query(User).filter(User.id.in_(user_ids)).all()  # perf-ok: 한 번에 묶어 읽는다


def user_names(db: Any, user_ids: set[int]) -> dict[int, str]:
    """직원 번호마다 이름을 한 번에 읽는다."""
    if not user_ids:
        return {}
    return {uid: name for uid, name in db.query(User.id, User.name).filter(User.id.in_(user_ids)).all()}


def user_cards(db: Any, user_ids: set[int]) -> dict[int, dict[str, Any]]:
    """직원 번호마다 이름과 아이디를 한 번에 읽는다."""
    if not user_ids:
        return {}
    return {
        user.id: {'name': user.name, 'username': user.username}
        for user in db.query(User).filter(User.id.in_(user_ids)).all()  # perf-ok: 한 번에 묶어 읽는다
    }


def recent_change_set_ids(db: Any, order_id: int, actor_user_id: Optional[int], limit: int) -> list[str]:
    """바뀐 칸마다 저장 묶음 번호를 최근 것부터 읽는다. 직원 번호를 주면 그 직원이 바꾼 것만 읽는다.

    한 묶음에서 여러 칸이 바뀌었으면 같은 번호가 여러 번 나온다.
    """
    query = (
        db.query(OrderFieldChange.change_set_id, OrderFieldChange.created_at)
        .filter(OrderFieldChange.order_id == order_id)
    )
    if actor_user_id is not None:
        query = query.filter(OrderFieldChange.actor_user_id == actor_user_id)
    rows = query.order_by(OrderFieldChange.id.desc()).limit(limit).all()
    return [change_set_id for change_set_id, _created_at in rows]


def changes_in_sets(db: Any, order_id: int, change_set_ids: list[str]) -> list[OrderFieldChange]:
    """고른 저장 묶음에서 바뀐 칸을 저장된 차례로 읽는다."""
    return (
        db.query(OrderFieldChange)
        .filter(OrderFieldChange.order_id == order_id)
        .filter(OrderFieldChange.change_set_id.in_(change_set_ids))
        .order_by(OrderFieldChange.id)
        .all()  # perf-ok: 묶음 수가 정해져 있다
    )
