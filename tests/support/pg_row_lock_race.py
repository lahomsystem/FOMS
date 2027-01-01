"""행 잠금 경합 PG 시험 여러 파일이 똑같이 복사해 쓰던 준비 함수와 fixture 를 모았다.

시험 파일이 이름 그대로 불러 쓴다(``pg_app`` 은 fixture 라 ``# noqa: F401``).
"""

from __future__ import annotations

import copy
import time

import pytest
from sqlalchemy.orm.attributes import flag_modified

import foms.api.drawing.erp_orders_revision as revision_api
import foms.platform.http as platform_http
from models import Order
from tests.postgres._helpers import pg_session as _session
from tests.postgres._helpers import wait_until_someone_waits

HOLD_SECONDS = 1.0


@pytest.fixture
def pg_app(pg_engine, monkeypatch):
    """전역 db_session 을 PG 엔진에 묶은 Flask 앱(테스트 끝에 원래 엔진으로 되돌린다)."""
    from app import app as flask_app
    from db import db_session, engine as default_engine

    db_session.remove()
    db_session.configure(bind=pg_engine)
    flask_app.config["TESTING"] = True
    monkeypatch.setattr(revision_api, "emit_erp_notification_to_users", lambda *a, **k: None)
    # 마지막 접속 기록은 전역 기본 엔진에 따로 붙어(SQLite, 테이블 없음) 로그만 시끄럽다 — 끈다.
    monkeypatch.setattr(platform_http, "touch_last_seen", lambda user: False)
    try:
        yield flask_app
    finally:
        db_session.remove()
        db_session.configure(bind=default_engine)


def hold_and_write(pg_engine, order_id, mutate, started, a_read, out=None):
    """연결 B: 행을 FOR UPDATE 로 쥐고 고친 뒤 커밋 전에 기다렸다가 커밋한다.

    ``a_read`` 가 있으면 A 가 읽었다는 신호까지 기다린다. ``out`` 을 주면 A 가 이 잠금에 막힌 것을 볼 때까지
    기다리고 보았는지를 ``out["blocked"]`` 에 남긴다. 둘 다 없으면 ``HOLD_SECONDS`` 만큼 기다린다.
    """
    s = _session(pg_engine)
    try:
        o = s.query(Order).filter(Order.id == order_id).with_for_update().one()
        sd = copy.deepcopy(o.structured_data)
        mutate(sd)
        o.structured_data = sd
        flag_modified(o, "structured_data")
        o.mutation_version = (o.mutation_version or 0) + 1
        s.flush()
        started.set()
        if a_read is not None:
            assert a_read.wait(10.0), "A 가 읽지 않았다"
        elif out is not None:
            out["blocked"] = wait_until_someone_waits(s)
        else:
            time.sleep(HOLD_SECONDS)
        s.commit()
    finally:
        s.close()


def final_state(pg_engine, order_id):
    s = _session(pg_engine)
    try:
        o = s.query(Order).filter(Order.id == order_id).one()
        return dict(o.structured_data), int(o.mutation_version)
    finally:
        s.close()
