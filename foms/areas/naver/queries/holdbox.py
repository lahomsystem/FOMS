"""담당이 정해지지 않은 네이버 주문과, 이름이 같은 직원을 찾는다."""

from __future__ import annotations

from sqlalchemy.orm import Session

from models import OrderAssignment, User


def is_owned_by(session: Session, order_id: int, username: str) -> bool:
    """이 주문의 지금 영업 담당이 주어진 계정인지."""
    row = (
        session.query(OrderAssignment.user_id)
        .join(User, User.id == OrderAssignment.user_id)
        .filter(
            OrderAssignment.order_id == int(order_id),
            OrderAssignment.domain == "SALES",
            OrderAssignment.active.is_(True),
            User.username == username,
        )
        .first()
    )
    return row is not None


def only_active_user_named(session: Session, name: str, *, except_username: str) -> User | None:
    """이름이 똑같은 활성 사용자가 딱 한 명이면 그 사람을 준다.

    Args:
        session: DB 세션.
        name: 찾을 이름.
        except_username: 후보에서 뺄 계정(사람이 아닌 계정).

    Returns:
        그 사용자. 없거나 동명이인이 있으면 ``None``. 잘못 고르면 남의 주문이 남에게 간다.
    """
    candidates = (
        session.query(User)
        .filter(
            User.name == name,
            User.is_active.is_(True),
            User.username != except_username,
        )
        .limit(2)
        .all()
    )
    return candidates[0] if len(candidates) == 1 else None
