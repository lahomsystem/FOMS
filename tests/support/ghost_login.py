"""네이버 유령 주문 시험 로그인 — 사용자 만들고 세션에 심기(복사본을 모았다)."""

from __future__ import annotations

from werkzeug.security import generate_password_hash

from db import db_session
from models import User


def login_ghost_user(client, uid: str, *, role: str = "ADMIN") -> User:
    """`gmeas_<역할>_<uid>` 사용자(CS 팀)를 만들어 로그인시킨다."""
    user = User(username=f"gmeas_{role.lower()}_{uid}", password=generate_password_hash("pw"),
                role=role, team="CS", name=f"{role} 사용자", is_active=True)
    db_session.add(user)
    db_session.commit()
    with client.session_transaction() as sess:
        sess["user_id"] = user.id
        sess["username"] = user.username
        sess["role"] = user.role
    return user
