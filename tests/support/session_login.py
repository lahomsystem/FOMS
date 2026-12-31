"""시험용 사용자를 세션에 로그인시키는 도우미 — 본문이 같던 복사본을 `login_new_user` 하나로 모았다.

사용자 만들기 자체는 `tests.support.users.create_user` 가 맡는다. 각 시험 파일은 기본값만 얹어 쓴다::

    _login = partial(login_new_user, role="STAFF", team=None)          # 아이디만 주면 되게
    from tests.support.session_login import login_new_user as _login   # 기본(ADMIN · CS 팀) 그대로
"""

import time

from db import db_session
from models import User
from tests.support.users import create_user


def login_user(client, user) -> None:
    """이미 만든 사용자(user.id · username · role)를 세션에 로그인시킨다.

    접속 시각은 방금 적은 것으로 해 둔다. 안 그러면 요청이 끝날 때 사용자 표를 한 번 더 고쳐, 무엇을 어떤
    차례로 저장했는지 보는 시험에 섞인다.
    """
    with client.session_transaction() as sess:
        sess["user_id"] = user.id
        sess["username"] = user.username
        sess["role"] = user.role
        sess["last_seen_touch_ts"] = time.time()


def login_new_user(
    client,
    username,
    role="ADMIN",
    team="CS",
    *,
    name=None,
    name_suffix="-name",
    password="pw",
    returns="id",
    **extra,
):
    """사용자를 만들고 세션에 로그인시킨 뒤 `returns`("id" 또는 "user")를 돌려준다.

    이름은 `name` 이 없으면 '<아이디><name_suffix>' 다. `extra` 는 User 의 다른 칸(sender_phone 등).
    """
    user = create_user(username, name, role=role, team=team, name_suffix=name_suffix,
                       password=password, **extra)
    login_user(client, user)
    return user.id if returns == "id" else user


def login_admin_user(client, username, *, name, team="CS", password="admin") -> User:
    """ADMIN 사용자를 만들고 세션에 직접 심은 뒤 User 를 돌려준다(값만 다르던 `_login_admin` 복사본 모음)."""
    return login_new_user(client, username, "ADMIN", team, name=name, password=password, returns="user")


def login_form(client, username, password="admin", *, follow_redirects=True):
    """/login 폼에 아이디 · 비밀번호를 보내 로그인하고 응답을 돌려준다."""
    return client.post("/login", data={"username": username, "password": password},
                       follow_redirects=follow_redirects)


def login_admin_form(client, username="channel-admin", password="admin", *, name="Channel Admin") -> User:
    """ADMIN 사용자(팀 없음)를 만들고 /login 폼으로 로그인(302)한 뒤 User 를 돌려준다."""
    user = create_user(username, name, role="ADMIN", password=password)
    assert login_form(client, username, password, follow_redirects=False).status_code == 302
    return user


def login_by_user_id(client, user_id) -> None:
    """DB 에서 사용자를 다시 읽어 세션에 로그인시킨다(user_id · username · role)."""
    login_user(client, db_session.get(User, user_id))
