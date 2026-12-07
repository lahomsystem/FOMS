"""시험용 사용자 만들기 — 여러 시험 파일에 똑같이 복사돼 있던 준비 함수를 한 곳에 모았다."""

from __future__ import annotations

from werkzeug.security import generate_password_hash

from db import db_session
from models import User


def make_user(username: str, *, role: str = "ADMIN", team: str | None = None) -> User:
    """사용자를 만들어 저장하고 돌려준다. 비밀번호는 'pw', 이름은 '<아이디> 이름'."""
    user = User(
        username=username,
        password=generate_password_hash("pw"),
        role=role,
        team=team,
        name=f"{username} 이름",
        is_active=True,
    )
    db_session.add(user)
    db_session.commit()
    return user
