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


def make_user_production_lead(username: str, *, role: str = "ADMIN", team: str | None = "PRODUCTION") -> User:
    """`make_user` 와 같되, 생산팀 일반 계정은 반장으로 만든다.

    생산팀 = 반장(제작 시작 · 완료 · 취소 · 보류 API 는 반장 · 관리자만 — 2026-11-29 답 54).
    """
    user = User(
        username=username,
        password=generate_password_hash("pw"),
        role=role,
        team=team,
        name=f"{username} 이름",
        is_active=True,
        production_lead=True if team == "PRODUCTION" and role != "ADMIN" else None,
    )
    db_session.add(user)
    db_session.commit()
    return user


def make_user_id(username, *, role="STAFF", team=None, is_active=True, raw_password="Abcdef12"):
    """User 를 만들고 정수 id 를 돌려준다(요청이 끝나 객체가 떨어져도 쓰도록). 이름은 '<아이디>-name'."""
    user = User(
        username=username,
        password=generate_password_hash(raw_password),
        role=role,
        team=team,
        name=f"{username}-name",
        is_active=is_active,
    )
    db_session.add(user)
    db_session.commit()
    return user.id


def make_admin_id(username: str) -> int:
    """팀 없는 ADMIN 을 만들고 id 를 돌려준다(이름은 '<아이디>-name')."""
    user = User(username=username, password=generate_password_hash("pw"), role="ADMIN",
                name=f"{username}-name", is_active=True)
    db_session.add(user)
    db_session.commit()
    return user.id


def make_user_tuple(username, role, team):
    """사용자를 만들고 (id, 아이디, 역할) 를 돌려준다(이름은 아이디와 같다)."""
    user = User(username=username, password=generate_password_hash("pw"), role=role,
                team=team, name=username, is_active=True)
    db_session.add(user)
    db_session.commit()
    return user.id, user.username, user.role
