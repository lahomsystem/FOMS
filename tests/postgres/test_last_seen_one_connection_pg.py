"""접속 시각을 적느라 요청 하나가 DB 연결을 둘 쥐지 않는지 진짜 연결 풀로 본다.

예전에는 요청이 쓰던 연결을 쥔 채 접속 시각을 적을 연결을 하나 더 기다렸다. 적을 때가 된 요청이 풀의
연결 수만큼 한꺼번에 오면 서로 기다리다 `pool_timeout` 이 지나서야 풀렸다. 연결이 하나뿐인 풀에서는 요청
하나로도 똑같이 막히므로 그것으로 확인한다.
"""

from __future__ import annotations

from datetime import datetime

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import QueuePool

from models import User

LONG_AGO = datetime(2026, 6, 18, 8, 0, 0)


@pytest.fixture
def one_connection_app(pg_test_database, pg_engine, monkeypatch):
    """전역 DB 를 연결이 하나뿐인 풀에 묶은 앱."""
    import db
    from app import app as flask_app

    engine = create_engine(pg_test_database, connect_args={"client_encoding": "utf8"}, poolclass=QueuePool,
                           pool_size=1, max_overflow=0, pool_timeout=1)
    default_engine = db.engine
    monkeypatch.setenv("FOMS_LAST_SEEN_TOUCH_SECONDS", "0")
    monkeypatch.setattr(db, "engine", engine)
    db.db_session.remove()
    db.db_session.configure(bind=engine)
    flask_app.config["TESTING"] = True
    try:
        yield flask_app
    finally:
        db.db_session.remove()
        db.db_session.configure(bind=default_engine)
        engine.dispose()


@pytest.mark.parametrize("url", ["/admin/users", "/erp/api/notifications/badge"])
def test_one_connection_is_enough_for_a_request(one_connection_app, pg_engine, monkeypatch, url):
    import foms.services.user_activity as activity

    logged: list[str] = []
    monkeypatch.setattr(activity, "log_handled_exception", logged.append)
    with Session(pg_engine) as s:
        user = User(username=f"seen_{len(url)}", password="x", role="ADMIN", name="홍길동", is_active=True, last_login=LONG_AGO)
        s.add(user)
        s.commit()
        who = {"user_id": user.id, "username": user.username, "role": user.role}
    client = one_connection_app.test_client()
    with client.session_transaction() as saved:
        saved.update(who)

    answer = client.get(url)

    with Session(pg_engine) as s:
        seen = s.get(User, who["user_id"]).last_login
    assert (answer.status_code, logged) == (200, [])
    assert seen > LONG_AGO
