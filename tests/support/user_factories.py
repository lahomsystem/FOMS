"""시험용 사용자 만들기 변형 모음 — 값만 조금씩 달랐던 `_make_user` · `_user` 복사본을 한 곳에 모았다.

각 시험 파일이 ``from tests.support.user_factories import make_user_with_name as _user`` 처럼 가져오거나,
기본값이 다르면 ``partial(make_user_with_id, name="...")`` 로 기본값만 얹어 쓴다.
비밀번호는 모두 'pw', 활성 사용자다.
"""

from __future__ import annotations

from werkzeug.security import generate_password_hash

from db import db_session
from models import User


def make_user_with_name(username, *, role: str, team: str | None, name: str) -> User:
    """이름까지 정해서 사용자를 만들어 저장하고 User 를 돌려준다."""
    user = User(username=username, password=generate_password_hash("pw"), role=role, team=team,
                name=name, is_active=True)
    db_session.add(user)
    db_session.commit()
    return user


def make_user_dict(username, role, team, name) -> dict:
    """사용자를 만들고 `{id, username, role}` 만 돌려준다(요청 뒤 ORM 인스턴스가 떨어져도 안전)."""
    user = make_user_with_name(username, role=role, team=team, name=name)
    return {"id": user.id, "username": user.username, "role": user.role}


def make_user_with_id(username, *, role: str = "ADMIN", team: str | None = "CS", name: str = "사용자") -> int:
    """사용자를 만들고 id 만 돌려준다(요청 teardown 이 세션을 걷으면 ORM 인스턴스가 떨어지므로 스칼라만 들고 다닌다)."""
    return make_user_with_name(username, role=role, team=team, name=name).id


def make_user_suffixed(username, *, role: str = "STAFF", team: str | None = None) -> User:
    """이름이 '<아이디>-name' 인 사용자를 만들고 User 를 돌려준다."""
    return make_user_with_name(username, role=role, team=team, name=f"{username}-name")


def make_user_suffixed_id(username, *, role: str = "STAFF", team: str | None = "CS") -> int:
    """이름이 '<아이디>-name' 인 사용자를 만들고 id 를 돌려준다."""
    return make_user_suffixed(username, role=role, team=team).id


def make_user_self_named(username: str, *, team: str = "DRAWING", role: str = "ADMIN") -> User:
    """이름이 아이디와 같은 사용자(기본 도면팀 ADMIN)를 만들고 User 를 돌려준다."""
    return make_user_with_name(username, role=role, team=team, name=username)
