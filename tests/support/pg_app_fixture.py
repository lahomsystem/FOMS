"""PG 시험 여러 곳에서 똑같이 쓰는 `pg_app` fixture.

각 시험 파일이 ``from tests.support.pg_app_fixture import pg_app  # noqa: F401`` 로 불러 쓴다.
"""

from __future__ import annotations

import pytest

import foms.platform.http as platform_http


@pytest.fixture
def pg_app(pg_engine, monkeypatch):
    """전역 db_session 을 PG 엔진에 묶은 Flask 앱(테스트 끝에 원래 엔진으로 되돌린다)."""
    from app import app as flask_app
    from db import db_session
    from db import engine as default_engine

    db_session.remove()
    db_session.configure(bind=pg_engine)
    flask_app.config["TESTING"] = True
    monkeypatch.setattr(platform_http, "touch_last_seen", lambda user: False)
    try:
        yield flask_app
    finally:
        db_session.remove()
        db_session.configure(bind=default_engine)
