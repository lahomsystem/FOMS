"""네이버 알림을 받을 관리자를 찾는다."""

from __future__ import annotations

from sqlalchemy.orm import Session

from models import User


def active_admins(session: Session) -> list[User]:
    """쓰고 있는 관리자 계정 모두."""
    return session.query(User).filter(User.role == "ADMIN", User.is_active.is_(True)).all()
