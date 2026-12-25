"""고객과 통화한 것을 주문에 적는다 — DB 를 읽는 곳."""

from __future__ import annotations

from typing import Any, Optional

from models import Order, User


def find_order(db: Any, order_id: int) -> Optional[Order]:
    """번호로 주문 하나를 읽는다."""
    return db.query(Order).filter(Order.id == order_id).first()


def _resolve_by_name(db: Any, user_id: Optional[int], username: Optional[str]) -> str:
    """통화한 사람의 이름. 없으면 로그인 아이디, 그것도 없으면 SYSTEM."""
    user = db.query(User).filter(User.id == user_id).first() if user_id else None
    if user and getattr(user, "name", None):
        return user.name
    return username or "SYSTEM"
