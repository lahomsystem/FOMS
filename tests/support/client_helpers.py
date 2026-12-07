"""시험용 클라이언트 만들기 — 본문이 같던 `_client` 복사본을 한 곳으로 모았다.

각 시험 파일이 ``from tests.support.client_helpers import client_for_user_id as _client`` 처럼 불러 쓴다.
"""

from db import db_session
from models import User
from tests.support.session_login import login_user


def client_for_user_id(app, user_id):
    """세션에 user_id 만 심은 클라이언트."""
    client = app.test_client()
    with client.session_transaction() as sess:
        sess["user_id"] = user_id
    return client


def client_for_user_id_or_anon(app, user_id):
    """user_id 가 None 이면 로그인 없는 클라이언트, 아니면 세션에 user_id 를 심은 클라이언트."""
    client = app.test_client()
    if user_id is not None:
        with client.session_transaction() as sess:
            sess["user_id"] = user_id
    return client


def client_for_user_or_anon(app, user):
    """user 가 None 이면 로그인 없는 클라이언트, 아니면 세션에 user.id 를 심은 클라이언트."""
    client = app.test_client()
    if user is not None:
        with client.session_transaction() as sess:
            sess["user_id"] = user.id
    return client


def client_logged_in(app, user):
    """user 로 로그인(user_id · username · role 을 세션에 심음)한 클라이언트."""
    client = app.test_client()
    login_user(client, user)
    return client


def client_logged_in_by_id(app, user_id):
    """DB 에서 사용자를 다시 읽어 그 사용자로 로그인한 클라이언트."""
    client = app.test_client()
    fresh = db_session.get(User, user_id)
    with client.session_transaction() as sess:
        sess["user_id"] = fresh.id
        sess["username"] = fresh.username
        sess["role"] = fresh.role
    return client
