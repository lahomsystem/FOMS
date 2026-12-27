"""할 일 담당자의 직원 줄을 읽는다 — DB 를 읽는 곳."""

from __future__ import annotations

from collections.abc import Iterable

from sqlalchemy.orm import Session

from models import User


def find_users(db: Session, user_ids: Iterable[int]) -> list[User]:
    """번호가 ``user_ids`` 에 드는 직원 모두."""
    return db.query(User).filter(User.id.in_(user_ids)).all()  # perf-ok: 주문에 적힌 담당자 번호만 한 번에 읽는다
