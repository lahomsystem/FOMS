"""주문 등록 화면에서 고를 담당자를 DB 에서 읽는다."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from models import User


def active_staff(db: Session) -> list[Any]:
    """쓰고 있는 계정의 이름 · 팀 · 역할을 이름 차례로 돌려준다."""
    return (
        db.query(User.name, User.team, User.role)
        .filter(User.is_active.is_(True))
        .order_by(User.name)
        .all()
    )
