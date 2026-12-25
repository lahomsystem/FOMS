"""급한 호출에 쓸 사람과 주문, 보낸 횟수를 읽는다."""

from __future__ import annotations

import datetime as dt_mod
from typing import Any

from sqlalchemy import func

from foms.services.notifications.recipients import INTERNAL_USERS_ONLY
from models import Notification, Order, User


def active_staff(db: Any) -> list[User]:
    """켜져 있는 우리 직원. 협력사 사람은 뺀다."""
    return db.query(User).filter(User.is_active == True, INTERNAL_USERS_ONLY).limit(500).all()  # perf-ok: 500명까지만 읽는다


def user_of(db: Any, user_id: Any) -> User | None:
    """이 번호의 사람. 없으면 None."""
    return db.query(User).filter(User.id == user_id).first()


def users_of(db: Any, user_ids: list[int]) -> dict[int, User]:
    """사람 번호로 찾은 사람들. 없는 번호는 빠진다."""
    return {u.id: u for u in db.query(User).filter(User.id.in_(user_ids)).limit(len(user_ids)).all()}


def order_of(db: Any, order_id: int) -> Order | None:
    """이 번호의 주문. 없으면 None."""
    return db.query(Order).filter(Order.id == order_id).first()


def calls_since(db: Any, sender_id: int, order_id: int, since: dt_mod.datetime) -> int:
    """``since`` 뒤에 이 사람이 이 주문으로 보낸 급한 호출 수. 받는 사람마다 한 번으로 센다."""
    return db.query(func.count(Notification.id)).filter(
        Notification.created_by_user_id == sender_id,
        Notification.order_id == order_id,
        Notification.notification_type == "URGENT_MENTION",
        Notification.created_at >= since,
    ).scalar() or 0
