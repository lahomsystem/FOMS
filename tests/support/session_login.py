"""시험용 사용자를 만들고 세션에 로그인시키는 도우미(본문이 같던 복사본을 한 곳으로 모았다).

각 시험 파일이 ``from tests.support.session_login import login_kw as _login`` 처럼 불러 쓴다.
"""

from werkzeug.security import generate_password_hash

from db import db_session
from models import User


def login_kw(client, *, username, role, team=None):
    """사용자를 만들고 세션에 로그인시킨 뒤 user id 를 돌려준다(키워드 전용 인자)."""
    user = User(
        username=username,
        password=generate_password_hash("pw"),
        role=role,
        team=team,
        name=f"{username}-name",
        is_active=True,
    )
    db_session.add(user)
    db_session.commit()
    uid = user.id
    with client.session_transaction() as sess:
        sess["user_id"] = uid
        sess["username"] = username
        sess["role"] = role
    return uid


def login_admin_cs(client, username, role="ADMIN", team="CS"):
    """사용자(기본 ADMIN · CS 팀)를 만들고 세션에 로그인시킨 뒤 user id 를 돌려준다."""
    user = User(
        username=username,
        password=generate_password_hash("pw"),
        role=role,
        team=team,
        name=f"{username}-name",
        is_active=True,
    )
    db_session.add(user)
    db_session.commit()
    with client.session_transaction() as sess:
        sess["user_id"] = user.id
        sess["username"] = username
        sess["role"] = role
    return user.id


def login_staff_cs(client, username: str, role: str = "STAFF") -> int:
    """사용자(기본 STAFF · CS 팀)를 만들고 세션에 로그인시킨 뒤 user id 를 돌려준다."""
    user = User(
        username=username,
        password=generate_password_hash("pw"),
        role=role,
        team="CS",
        name=f"{username}-name",
        is_active=True,
    )
    db_session.add(user)
    db_session.commit()
    uid = user.id
    with client.session_transaction() as sess:
        sess["user_id"] = uid
        sess["username"] = username
        sess["role"] = role
    return uid


def login_user_cs(client, username: str, role: str = "ADMIN") -> User:
    """사용자(기본 ADMIN · CS 팀, 이름은 아이디와 같다)를 만들고 세션에 로그인시킨 뒤 User 를 돌려준다."""
    user = User(
        username=username,
        password=generate_password_hash("pw"),
        role=role,
        team="CS",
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


def login_user(client, user) -> None:
    """이미 만든 사용자(user.id · username · role)를 세션에 로그인시킨다."""
    with client.session_transaction() as sess:
        sess["user_id"] = user.id
        sess["username"] = user.username
        sess["role"] = user.role


def login_admin_user(client, username, *, name, team="CS", password="admin") -> User:
    """ADMIN 사용자를 만들고 세션에 직접 심은 뒤 User 를 돌려준다(값만 다르던 `_login_admin` 복사본 모음)."""
    user = User(
        username=username,
        password=generate_password_hash(password),
        role="ADMIN",
        team=team,
        name=name,
        is_active=True,
    )
    db_session.add(user)
    db_session.commit()
    with client.session_transaction() as sess:
        sess["user_id"] = user.id
        sess["username"] = user.username
        sess["role"] = user.role
    return user


def login_admin_form(client, username="channel-admin", password="admin", *, name="Channel Admin") -> User:
    """ADMIN 사용자를 만들고 /login 폼으로 로그인(302)한 뒤 User 를 돌려준다."""
    user = User(
        username=username,
        password=generate_password_hash(password),
        role="ADMIN",
        name=name,
    )
    db_session.add(user)
    db_session.commit()
    response = client.post(
        "/login",
        data={"username": username, "password": password},
        follow_redirects=False,
    )
    assert response.status_code == 302
    return user


def login_cs_user_id(client, username: str, role: str = "ADMIN") -> int:
    """사용자(기본 ADMIN · CS 팀, 이름은 아이디와 같다)를 만들고 세션에 로그인시킨 뒤 user id 를 돌려준다."""
    user = User(
        username=username,
        password=generate_password_hash("pw"),
        role=role,
        team="CS",
        name=username,
        is_active=True,
    )
    db_session.add(user)
    db_session.commit()
    user_id = int(user.id)
    with client.session_transaction() as sess:
        sess["user_id"] = user_id
        sess["username"] = username
        sess["role"] = role
    return user_id


def login_by_user_id(client, user_id) -> None:
    """DB 에서 사용자를 다시 읽어 세션에 로그인시킨다(user_id · username · role)."""
    fresh = db_session.get(User, user_id)
    with client.session_transaction() as sess:
        sess["user_id"] = fresh.id
        sess["username"] = fresh.username
        sess["role"] = fresh.role
