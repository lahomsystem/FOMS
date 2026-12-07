"""시험용 사용자 만들기 — 여러 시험 파일에 흩어져 있던 준비 함수를 `create_user` 하나로 모았다.

각 시험 파일이 기본값만 얹어 `partial` 로 쓴다::

    _make_user = partial(create_user, role="STAFF", team="SALES", returns="id")

`create_user` 의 인자(기본값은 가장 흔한 쪽)::

    username        아이디(필수).
    name            이름. 안 주면 ``<아이디><name_suffix>`` (name_suffix 기본은 빈 글).
    role · team     역할(기본 STAFF) · 팀(기본 없음).
    password        로그인 비밀번호(기본 'pw').
    hash_password   False 면 비밀번호를 해시하지 않고 그대로 저장한다(푸시 시험의 'x').
    is_active       활성 여부(기본 True).
    commit          True 면 commit, False 면 flush 만 한다 — 세션 처리가 시험마다 달라서 그대로 살렸다.
    returns         돌려줄 모양 — "user"(User) · "id" · "dict"({id, username, role}) ·
                    "tuple"((id, username, role)) · "snapshot"(요청 사이 세션 분리에 안전한 값 묶음).
    extra           User 의 다른 칸(sender_phone · production_lead 등)을 그대로 넘긴다.
"""

from __future__ import annotations

from types import SimpleNamespace

from werkzeug.security import generate_password_hash

from db import db_session
from models import User


def _shape(user: User, returns: str):
    if returns == "user":
        return user
    if returns == "id":
        return user.id
    if returns == "dict":
        return {"id": user.id, "username": user.username, "role": user.role}
    if returns == "tuple":
        return user.id, user.username, user.role
    if returns == "snapshot":
        return SimpleNamespace(id=user.id, username=user.username, role=user.role, name=user.name)
    raise ValueError(f"returns 는 user · id · dict · tuple · snapshot 중 하나여야 한다: {returns!r}")


def create_user(
    username,
    name=None,
    *,
    role="STAFF",
    team=None,
    name_suffix="",
    password="pw",
    hash_password=True,
    is_active=True,
    commit=True,
    returns="user",
    **extra,
):
    """사용자 1명을 만들어 저장(commit 또는 flush)하고 `returns` 모양으로 돌려준다."""
    user = User(
        username=username,
        password=generate_password_hash(password) if hash_password else password,
        role=role,
        team=team,
        name=name if name is not None else f"{username}{name_suffix}",
        is_active=is_active,
        **extra,
    )
    db_session.add(user)
    if commit:
        db_session.commit()
    else:
        db_session.flush()
    return _shape(user, returns)


def make_user(username: str, *, role: str = "ADMIN", team: str | None = None) -> User:
    """사용자를 만들어 저장하고 돌려준다. 비밀번호는 'pw', 이름은 '<아이디> 이름'."""
    return create_user(username, role=role, team=team, name_suffix=" 이름")


def make_user_production_lead(username: str, *, role: str = "ADMIN", team: str | None = "PRODUCTION") -> User:
    """`make_user` 와 같되, 생산팀 일반 계정은 반장으로 만든다.

    생산팀 = 반장(제작 시작 · 완료 · 취소 · 보류 API 는 반장 · 관리자만 — 2026-11-29 답 54).
    """
    lead = True if team == "PRODUCTION" and role != "ADMIN" else None
    return create_user(username, role=role, team=team, name_suffix=" 이름", production_lead=lead)


def seed_admin(app, username: str) -> int:
    """앱 안에서 ADMIN(CS 팀, 비밀번호 'admin')이 없으면 만들고 id 를 돌려준다."""
    with app.app_context():
        row = db_session.query(User).filter_by(username=username).first()
        if row is None:
            row = create_user(username, role="ADMIN", team="CS", password="admin")
        return int(row.id)
