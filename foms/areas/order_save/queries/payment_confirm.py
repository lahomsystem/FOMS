"""입금 확인을 적을 때 DB 에서 읽는 것."""

from __future__ import annotations

from typing import Any, Optional

from models import Order, User


def lock_active_order(db: Any, order_id: Any) -> Optional[Order]:
    """지우지 않았고 초안도 아닌 주문 하나를 잠그고 읽는다.

    다른 사람이 저장하는 중이면 끝나기를 기다린다. 먼저 읽으면 그 사람이 적은 금액을 옛 값으로 되돌린다.
    """
    return (db.query(Order).filter(Order.id == order_id, Order.active_filter())
            .populate_existing().with_for_update().first())


def find_user(db: Any, user_id: Any) -> Optional[User]:
    """번호로 찾은 사람 하나."""
    return db.query(User).filter(User.id == user_id).first()
