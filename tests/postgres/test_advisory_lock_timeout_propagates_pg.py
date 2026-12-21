"""PG 레인: 잠금 대기가 statement_timeout 에 끊기면 두 잠금 함수가 오류를 삼키지 않고 올려 보낸다.

- 한 연결이 같은 키로 잠금을 쥐고 있으면, 상한 200ms 연결의 잠금 시도는 57014 로 끊긴다.
- 삼키면 트랜잭션이 망가진 채 다음 쿼리가 InFailedSqlTransaction 으로 죽으므로 DBAPIError 로 그대로 올라와야 한다.
- 음성 대조군: 아무도 잠금을 쥐지 않았으면 오류 없이 지나간다.
"""

from __future__ import annotations

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from foms.api.erp_orders_structured import _lock_draft_token_if_supported
from foms.services.orders.as_upload_anchor import lock_as_upload_anchor
from tests.postgres.test_db_connect_timeouts_pg import _connect

_TOKEN = "lock-timeout-token"
_ORDER_ID = 987654321


def _draft(db) -> None:
    _lock_draft_token_if_supported(db, _TOKEN)


def _anchor(db) -> None:
    lock_as_upload_anchor(db, _ORDER_ID)


_CASES = [
    pytest.param(_draft, f"erp-draft:{_TOKEN}", id="draft_token"),
    pytest.param(_anchor, f"as-upload-anchor:{_ORDER_ID}", id="as_upload_anchor"),
]


@pytest.fixture
def waiter_engine(pg_admin_url):
    engine = create_engine(
        "postgresql+psycopg://",
        creator=lambda: _connect(pg_admin_url, {"FOMS_DB_STATEMENT_TIMEOUT_MS": "200"}),
    )
    try:
        yield engine
    finally:
        engine.dispose()


@pytest.mark.parametrize(("lock_fn", "lock_key"), _CASES)
def test_lock_wait_timeout_is_raised(pg_admin_url, waiter_engine, lock_fn, lock_key) -> None:
    holder = _connect(pg_admin_url, {})
    try:
        holder.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (lock_key,))  # 트랜잭션이 열린 채 쥔다
        with Session(waiter_engine) as session:
            with pytest.raises(DBAPIError) as caught:
                lock_fn(session)
            assert getattr(caught.value.orig, "sqlstate", None) == "57014"
    finally:
        holder.rollback()
        holder.close()


@pytest.mark.parametrize(("lock_fn", "lock_key"), _CASES)
def test_lock_free_passes_without_error(waiter_engine, lock_fn, lock_key) -> None:
    """음성 대조군: 잠금을 쥔 연결이 없으면 같은 길로 오류 없이 지나간다."""
    with Session(waiter_engine) as session:
        lock_fn(session)
        assert session.execute(text("SELECT 1")).scalar() == 1
        session.rollback()
