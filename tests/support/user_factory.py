"""시험용 사용자 만들기 · 로그인 — 여러 시험 파일에 똑같이 복사돼 있던 준비 함수를 한 곳에 모았다.

각 시험 파일이 ``from tests.support.user_factory import make_named_user as _make_user`` 처럼 불러 쓴다.
비밀번호는 'pw'(``make_user_pass`` · ``make_user_snapshot`` 만 'pass'), 이름은 아이디와 같다.
"""

from __future__ import annotations

from types import SimpleNamespace

from werkzeug.security import generate_password_hash

from db import db_session
from models import User


def login_named_user(client, username: str, team: str | None, role: str = "STAFF") -> User:
    """주어진 팀·권한으로 사용자를 만들고 세션에 로그인시킨다."""
    user = User(
        username=username,
        password=generate_password_hash("pw"),
        role=role,
        team=team,
        name=username,
        is_active=True,
    )
    db_session.add(user)
    db_session.commit()
    with client.session_transaction() as sess:
        sess["user_id"] = user.id
        sess["username"] = user.username
        sess["role"] = user.role
    return user


def make_named_user(*, role: str, team: str, username: str) -> User:
    """대시보드/라우트 테스트용 사용자 1명."""
    user = User(
        username=username,
        password=generate_password_hash("pw"),
        role=role,
        team=team,
        name=username,
        is_active=True,
    )
    db_session.add(user)
    db_session.commit()
    return user


def make_user_pass(username, *, role="ADMIN", team=None, name=None):
    """비밀번호 'pass' 사용자 1명(이름을 안 주면 아이디와 같다)."""
    user = User(
        username=username,
        password=generate_password_hash("pass"),
        role=role,
        team=team,
        name=name or username,
        is_active=True,
    )
    db_session.add(user)
    db_session.commit()
    return user


def make_user_snapshot(username: str, *, role: str, team: str) -> SimpleNamespace:
    """사용자를 만들고 요청 사이 세션 분리에 안전한 값 묶음을 돌려준다."""
    user = User(username=username, password=generate_password_hash("pass"), role=role,
                team=team, name=username, is_active=True)
    db_session.add(user)
    db_session.commit()
    return SimpleNamespace(id=user.id, username=user.username, role=user.role, name=user.name)


def make_user_dict(username: str, *, role: str, team: str, name: str) -> dict:
    """사용자를 만들고 ``{id, username, role}`` 묶음을 돌려준다."""
    user = User(
        username=username,
        password=generate_password_hash("pw"),
        role=role,
        team=team,
        name=name,
        is_active=True,
    )
    db_session.add(user)
    db_session.commit()
    return {"id": user.id, "username": user.username, "role": user.role}


def make_flushed_user(username, name, role="STAFF", team=None, is_active=True):
    """커밋 없이 flush 만 한 사용자(비밀번호는 'x')."""
    user = User(username=username, password="x", name=name, role=role, team=team,
                is_active=is_active)
    db_session.add(user)
    db_session.flush()
    return user


def login_by_user_id(client, user_id):
    """user_id 로 fresh 조회 후 세션에 로그인 상태를 심는다(detach 회피)."""
    user = db_session.get(User, user_id)
    with client.session_transaction() as sess:
        sess["user_id"] = user.id
        sess["username"] = user.username
        sess["role"] = user.role
