"""파일 올리기 앞단 훅 ``db.release_tx_before_upload_body`` — 언제 트랜잭션을 닫고 언제 가만히 있는지 (SQLite).

닫는 쪽(본문을 읽기 전에 ``in_transaction()`` 이 False 인지, 느린 회선에서도 올리기가 끝나는지)은 PG 레인
``tests/postgres/test_release_tx_before_upload_body_pg.py`` 가 잰다. 여기서는 훅의 갈림길만 본다.
"""

from __future__ import annotations

import io

import pytest
from flask import g, request
from sqlalchemy import text
from sqlalchemy.orm import Session

from db import db_session, release_tx_before_upload_body
from foms.platform import request_limits
from models import User

UPLOAD_PATH = "/api/orders/1/attachments"  # 매니페스트의 legacy 칸(파일 20)
NORMAL_PATH = "/api/orders/1/memo"  # 매니페스트에 없다 — normal 칸


def _multipart() -> dict:
    return {"file": (io.BytesIO(b"abc"), "a.txt")}


@pytest.fixture
def rollbacks(monkeypatch):
    """``Session.rollback`` 호출 수를 센다(원래 동작은 그대로 부른다)."""
    calls: list[int] = []
    original = Session.rollback

    def counting(self, *args, **kwargs):
        calls.append(1)
        return original(self, *args, **kwargs)

    monkeypatch.setattr(Session, "rollback", counting)
    return calls


def _open_tx() -> None:
    db_session.execute(text("SELECT 1"))
    assert db_session().in_transaction()


def _call_hook(app, rollbacks, path=UPLOAD_PATH, method="POST", logged_in=True, tx_open_at_start=False, **req):
    """요청 문맥 안에서 훅 하나만 부르고 ``(본문을 읽었는가, 훅이 부른 rollback 수)`` 를 돌려준다.

    요청 문맥을 나갈 때 teardown 이 하는 rollback 은 세지 않는다 — 훅 호출 앞뒤만 잰다.
    """
    with app.test_request_context(path, method=method, **req):
        g.current_user = object() if logged_in else None
        g._db_tx_open_at_start = tx_open_at_start
        _open_tx()
        before = len(rollbacks)
        assert release_tx_before_upload_body() is None
        return "files" in request.__dict__, len(rollbacks) - before


def test_logged_in_multipart_upload_closes_tx_then_reads_body(app, rollbacks) -> None:
    assert _call_hook(app, rollbacks, data=_multipart()) == (True, 1)


def test_json_write_does_not_roll_back(app, rollbacks) -> None:
    assert _call_hook(app, rollbacks, json={"a": 1}) == (False, 0)


def test_get_does_not_roll_back(app, rollbacks) -> None:
    assert _call_hook(app, rollbacks, method="GET") == (False, 0)


@pytest.mark.parametrize("path", [NORMAL_PATH, "/login", "/api/foms/rum", "/api/production/pen-log"])
def test_non_upload_surfaces_are_left_alone(app, rollbacks, path) -> None:
    """normal · login · telemetry 와 파일 0 인 작은 JSON 칸은 건드리지 않는다."""
    assert _call_hook(app, rollbacks, path=path, data=_multipart()) == (False, 0)


def test_anonymous_multipart_body_is_not_read(app, rollbacks) -> None:
    assert _call_hook(app, rollbacks, logged_in=False, data=_multipart()) == (False, 0)


def test_session_with_pending_changes_is_not_rolled_back(app, rollbacks) -> None:
    with app.test_request_context(UPLOAD_PATH, method="POST", data=_multipart()):
        g.current_user = object()
        g._db_tx_open_at_start = False
        db_session.add(User(username="pending_u", password="x", role="STAFF", name="대기"))  # new
        assert release_tx_before_upload_body() is None
        assert "files" not in request.__dict__
        assert rollbacks == []
        db_session.expunge_all()  # 시험이 넣은 대기 행은 버린다(rollback 을 세지 않으려 expunge)
    db_session.remove()


def test_tx_open_before_request_or_unknown_start_is_left_alone(app, rollbacks) -> None:
    assert _call_hook(app, rollbacks, tx_open_at_start=True, data=_multipart()) == (False, 0)
    with app.test_request_context(UPLOAD_PATH, method="POST", data=_multipart()):
        g.current_user = object()  # 시작 상태를 적지 않았다 — 모르면 건드리지 않는다
        _open_tx()
        assert release_tx_before_upload_body() is None
        assert rollbacks == [] and "files" not in request.__dict__


def test_is_upload_surface_follows_manifest() -> None:
    assert request_limits.is_upload_surface(UPLOAD_PATH)
    assert request_limits.is_upload_surface("/api/orders/1/final-pen")
    for path in (NORMAL_PATH, "/login", "/api/foms/rum", "/api/production/pen-log", "/api/upload/session"):
        assert not request_limits.is_upload_surface(path), path


def test_anonymous_upload_is_refused_before_body_is_read(app, monkeypatch) -> None:
    """로그인 없는 업로드는 정책 가드가 401 로 돌려보내고, 그때까지 본문은 한 바이트도 읽히지 않는다."""
    reads: list[int] = []
    original = request_limits._wrap_input_stream

    class Spy(io.RawIOBase):
        def __init__(self, inner):
            self._inner = inner

        def readable(self):
            return True

        def readinto(self, buf):
            reads.append(len(buf))
            data = self._inner.read(len(buf))
            buf[: len(data)] = data
            return len(data)

    def spying(environ, cap):
        original(environ, cap)
        environ["wsgi.input"] = Spy(environ["wsgi.input"])

    monkeypatch.setattr(request_limits, "_wrap_input_stream", spying)
    app.config["AUTH_POLICY_ENABLED"] = True
    try:
        resp = app.test_client().post(UPLOAD_PATH, data=_multipart(), content_type="multipart/form-data")
    finally:
        app.config.pop("AUTH_POLICY_ENABLED", None)
    assert resp.status_code in (401, 302), resp.status_code
    assert reads == []
