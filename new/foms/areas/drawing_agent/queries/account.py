"""AI 도면팀원 계정을 찾고 만든다."""

from __future__ import annotations

from sqlalchemy.orm import Session

from models import User


def find_account(db: Session, username: str) -> User | None:
    """아이디가 같은 계정을 찾는다."""
    return db.query(User).filter(User.username == username).first()


def add_account(db: Session, username: str, password_hash: str, name: str) -> User:
    """로그인할 수 없는 보기 전용 계정을 만든다. 커밋은 부르는 쪽이 한다."""
    user = User(username=username, password=password_hash, name=name, role='VIEWER', team=None, is_active=False)
    db.add(user)
    db.flush()
    return user
