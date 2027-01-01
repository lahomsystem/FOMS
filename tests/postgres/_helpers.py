"""PG 시험 여러 파일에 글자까지 똑같이 복사돼 있던 도우미 · fixture 를 한 곳으로 모았다.

각 시험 파일이 ``from tests.postgres._helpers import pg_session as _session`` 처럼 원래 이름으로 불러 쓴다.
호스트 가드는 ``conftest.py`` 의 ``pg_engine`` · ``pg_test_database`` 가 그대로 맡는다.
"""

from __future__ import annotations

import itertools
import time
from typing import Iterator

import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import text
from sqlalchemy.engine import Connection
from sqlalchemy.orm import Session, sessionmaker

import db as db_module
from foms.services import audit_writer
from foms.services.datetime_kst import now_utc_naive
from models import Order


def pg_session(pg_engine):
    """pg_engine 기반 독립 연결/세션(동시성 시험용 다중 커밋)."""
    return sessionmaker(bind=pg_engine)()


# 이 연결 뒤에 줄을 선 연결 수. 둘째로 온 연결은 쥔 쪽이 아니라 첫째에게 막히므로 줄을 끝까지 따라간다.
# 내 뒤의 줄만 세므로 같은 서버에서 도는 다른 시험의 기다림은 섞이지 않는다.
_WAITING_BEHIND_ME = text("""
WITH RECURSIVE queued AS (SELECT DISTINCT pid FROM pg_locks WHERE NOT granted),
behind(pid) AS (
    SELECT pid FROM queued WHERE pg_backend_pid() = ANY(pg_blocking_pids(pid))
    UNION
    SELECT q.pid FROM queued q JOIN behind b ON b.pid = ANY(pg_blocking_pids(q.pid))
)
SELECT count(*) FROM behind
""")


def wait_until_someone_waits(session: Session, waiters: int = 1, timeout: float = 10.0) -> bool:
    """``session`` 이 쥔 잠금 뒤에 ``waiters`` 개 연결이 줄을 설 때까지 기다린다.

    잠금을 쥔 쪽이 커밋 직전에 부른다. 시간을 세는 대신 상대가 정말 막혔는지를 데이터베이스에
    물으므로, PC 가 바빠 상대의 출발이 늦어도 결과가 같다. 줄이 선 것을 보면 True,
    ``timeout`` 초가 다 되면 False.
    """
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if session.execute(_WAITING_BEHIND_ME).scalar() >= waiters:
            return True
        time.sleep(0.02)
    return False


def utc_now():
    """DB 에 넣는 UTC naive 현재 시각."""
    return now_utc_naive()


_CALLS = itertools.count()


def time_suffix() -> str:
    """시험 간 충돌을 막는 시간 기반 접미사. 시계가 몇 밀리초씩 건너뛰어도 겹치지 않게 부를 때마다 하나씩 더한다."""
    return str((int(time.time() * 1_000_000) + next(_CALLS)) % 10_000_000)


def run_migration(conn, func) -> None:
    """``op`` 프록시를 이 커넥션에 묶고 마이그레이션 함수를 실행한다(운영 경로 그대로)."""
    context = MigrationContext.configure(conn)
    with Operations.context(context):
        func()


@pytest.fixture
def ddl_conn(pg_engine) -> Iterator[Connection]:
    """DDL 전용 커넥션 — 트랜잭션 안에서만 돌고 항상 rollback(스키마 무오염)."""
    connection = pg_engine.connect()
    trans = connection.begin()
    connection.execute(text("SET LOCAL lock_timeout = '10s'"))
    try:
        yield connection
    finally:
        if trans.is_active:
            trans.rollback()
        connection.close()


@pytest.fixture
def audit_engine_on_lane(pg_test_database, monkeypatch) -> Iterator[None]:
    """감사 헬퍼가 레인 DB 를 보도록 ``db.DB_URL`` 을 갈아끼운다(운영 코드 경로 그대로)."""
    audit_writer.reset_audit_engine()
    audit_writer.reset_dedupe_cache()
    # str(URL)은 비밀번호를 ***로 마스킹한다(SQLAlchemy hide_password 기본) —
    # CI 레인처럼 비번 있는 DSN에서 인증 실패하므로 원문 렌더가 필수다.
    monkeypatch.setattr(
        db_module, "DB_URL", pg_test_database.render_as_string(hide_password=False)
    )
    yield
    audit_writer.reset_audit_engine()
    audit_writer.reset_dedupe_cache()


def make_plain_order(session) -> Order:
    """기본 주문 1건을 커밋해 돌려준다."""
    o = Order(received_date="2026-07-24", customer_name="홍길동",
              phone="010-0000-0000", address="서울", product="침대")
    session.add(o)
    session.commit()
    return o


def create_wd_tables(pg_engine):
    """test DB 에 WDCalculator(V1) 테이블을 생성(public schema — test engine 기본 search_path)."""
    from wdcalculator_db import WDCalculatorBase

    WDCalculatorBase.metadata.create_all(bind=pg_engine)


def add_estimate_match(session, estimate_id, order_id) -> int:
    """견적-주문 매칭 행 1건을 flush 해 id 를 돌려준다."""
    from wdcalculator_models import EstimateOrderMatch

    m = EstimateOrderMatch(estimate_id=estimate_id, order_id=order_id)
    session.add(m)
    session.flush()
    return m.id
