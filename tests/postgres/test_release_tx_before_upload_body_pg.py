"""PG 레인: 느린 회선의 파일 올리기가 DB 연결을 'idle in transaction' 으로 붙잡지 않는다 (훅 ``db.release_tx_before_upload_body``).

``_set_current_user`` 가 사용자를 읽는 순간 열린 트랜잭션이, 처리기가 본문을 처음 읽을 때까지 그대로 남아 있었다.

* 훅이 켜져 있으면: 본문의 첫 읽기에서 세션의 ``in_transaction()`` 이 False 이고, 읽는 내내 False 다.
  ``idle_in_transaction_session_timeout=500ms`` 연결로 읽을 때마다 0.3초씩 늦춰도 올리기가 끝나고, 만료된
  ``g.current_user`` 는 본문을 다 읽은 뒤 다시 읽혀 이름이 돌아온다.
* 음성 대조군(훅을 앱에서 뺀다): 같은 조건에서 첫 읽기에 ``in_transaction()`` 이 True 이고, 연결이 서버에 끊겨 올리기가 실패한다.

``FOMS_TEST_DATABASE_URL`` 미설정이면 conftest 가 레인을 건너뛴다. 이름은 모두 지어낸 값이다.
"""

from __future__ import annotations

import io
import time

import pytest
from flask import g, jsonify, request
from sqlalchemy import create_engine
from sqlalchemy.pool import NullPool
from werkzeug.security import generate_password_hash

import db as db_module
import foms.platform.http as platform_http
from foms.platform import request_limits
from models import User
from tests.postgres._helpers import pg_session as _session

PROBE_PATH = "/api/__upload_tx_probe"
_DELAY_SECONDS = 0.3
_IDLE_LIMIT_MS = 500


def _register_probe_route(app) -> None:
    """파일을 받아 읽고, 사용자 이름과 읽은 크기를 돌려주는 시험 전용 길(공유 앱에 한 번만 단다)."""
    if "upload_tx_probe" in app.view_functions:
        return

    def upload_tx_probe():
        size = len(request.files["file"].read())
        return jsonify({"size": size, "name": g.current_user.name})

    was_locked = app._got_first_request
    app._got_first_request = False
    try:
        app.add_url_rule(PROBE_PATH, "upload_tx_probe", upload_tx_probe, methods=["POST"])
    finally:
        app._got_first_request = was_locked


@pytest.fixture
def upload_app(pg_test_database, monkeypatch):
    """전역 ``db_session`` 을 'idle in transaction 500ms 에 끊기는' PG 연결에 묶은 앱과, 본문 읽기 기록."""
    from app import app as flask_app

    engine = create_engine(
        pg_test_database,
        connect_args={"client_encoding": "utf8", "options": f"-c idle_in_transaction_session_timeout={_IDLE_LIMIT_MS}"},
        poolclass=NullPool,
    )
    from db import db_session, engine as default_engine

    db_session.remove()
    db_session.configure(bind=engine)
    flask_app.config["TESTING"] = True
    monkeypatch.setattr(platform_http, "touch_last_seen", lambda user: False)
    _register_probe_route(flask_app)
    monkeypatch.setattr(
        request_limits,
        "_COMPILED_MANIFEST",
        request_limits._COMPILED_MANIFEST + ((request_limits.re.compile(r"^" + PROBE_PATH + r"$"), request_limits.BodyCap(
            PROBE_PATH, request_limits._LEGACY_CAP, 1, "legacy")),),
    )

    reads: list[bool] = []  # 읽을 때마다 '그때 세션이 트랜잭션 안인가'
    original_wrap = request_limits._wrap_input_stream

    class SlowSpy(io.RawIOBase):
        def __init__(self, inner):
            self._inner = inner

        def readable(self):
            return True

        def readinto(self, buf):
            reads.append(db_session.registry.has() and db_session().in_transaction())
            time.sleep(_DELAY_SECONDS)
            data = self._inner.read(len(buf))
            buf[: len(data)] = data
            return len(data)

    def wrapping(environ, cap):
        original_wrap(environ, cap)
        if environ.get("PATH_INFO") == PROBE_PATH:
            environ["wsgi.input"] = SlowSpy(environ["wsgi.input"])

    monkeypatch.setattr(request_limits, "_wrap_input_stream", wrapping)
    try:
        yield flask_app, reads
    finally:
        db_session.remove()
        db_session.configure(bind=default_engine)
        engine.dispose()


def _seed_user(pg_engine) -> tuple[int, str, str]:
    s = _session(pg_engine)
    try:
        user = User(username=f"up_{int(time.time() * 1000) % 10_000_000}", password=generate_password_hash("pw"), role="STAFF",
                    team="SALES", name="윤업로드", is_active=True)
        s.add(user)
        s.commit()
        return user.id, user.username, user.role
    finally:
        s.close()


def _upload(app, actor):
    client = app.test_client()
    with client.session_transaction() as sess:
        sess["user_id"], sess["username"], sess["role"] = actor
    body = {"file": (io.BytesIO(b"x" * 300_000), "big.bin")}  # 읽기가 여러 번 나뉠 크기
    return client.post(PROBE_PATH, data=body, content_type="multipart/form-data")


def test_hook_closes_tx_before_body_so_slow_upload_survives(pg_engine, upload_app) -> None:
    app, reads = upload_app
    actor = _seed_user(pg_engine)
    resp = _upload(app, actor)
    assert resp.status_code == 200, resp.get_data(as_text=True)
    assert resp.get_json() == {"size": 300_000, "name": "윤업로드"}
    assert len(reads) >= 3, reads
    assert not any(reads), reads  # 첫 읽기부터 마지막까지 트랜잭션이 닫혀 있었다


def test_without_hook_tx_stays_open_and_server_drops_connection(pg_engine, upload_app, monkeypatch) -> None:
    """음성 대조군: 훅을 앱에서 빼면 첫 읽기에 트랜잭션이 열려 있고, 느린 읽기 동안 연결이 끊긴다."""
    app, reads = upload_app
    funcs = [f for f in app.before_request_funcs[None] if f is not db_module.release_tx_before_upload_body]
    assert len(funcs) == len(app.before_request_funcs[None]) - 1, "훅이 앱에 등록돼 있어야 이 대조가 뜻이 있다"
    monkeypatch.setitem(app.before_request_funcs, None, funcs)
    actor = _seed_user(pg_engine)
    try:
        resp = _upload(app, actor)
        failed = resp.status_code != 200
    except Exception:
        failed = True
    assert reads and reads[0] is True, reads
    assert failed, "훅이 없으면 500ms 넘게 열린 트랜잭션을 서버가 끊어 올리기가 실패해야 한다"
