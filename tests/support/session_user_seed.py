"""시험용 사용자 만들기 세 가지 — 여러 시험 파일에 똑같이 복사돼 있던 준비 함수를 모았다.

``users.py`` · ``session_login.py`` 와 비밀번호 · 이름 규칙이 달라 따로 둔다.
"""

from __future__ import annotations

from werkzeug.security import generate_password_hash

from db import db_session
from models import User


def login_with_session(client, *, username, role, team):
    """사용자(비밀번호 'x', 이름 '<아이디>-name')를 만들고 세션에 직접 심은 뒤 User 를 돌려준다."""
    user = User(
        username=username,
        password=generate_password_hash("x"),
        role=role,
        team=team,
        name=f"{username}-name",
        is_active=True,
    )
    db_session.add(user)
    db_session.commit()
    with client.session_transaction() as sess:
        sess["user_id"] = user.id
        sess["username"] = user.username
        sess["role"] = user.role
    return user


def make_construction_user(username: str) -> User:
    """시공팀 ADMIN 사용자(이름 '시공담당', 비밀번호 'x')를 만들어 저장하고 돌려준다."""
    user = User(
        username=username,
        password=generate_password_hash("x"),
        role="ADMIN",
        team="CONSTRUCTION",
        name="시공담당",
        is_active=True,
    )
    db_session.add(user)
    db_session.commit()
    return user


def make_named_user(username, *, role, team, name):
    """역할 · 팀 · 이름을 받아 사용자(비밀번호 'pass')를 만들어 저장하고 돌려준다."""
    user = User(
        username=username,
        password=generate_password_hash("pass"),
        role=role,
        team=team,
        name=name,
        is_active=True,
    )
    db_session.add(user)
    db_session.commit()
    return user
