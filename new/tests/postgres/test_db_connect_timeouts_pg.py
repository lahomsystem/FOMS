"""PG 레인: ``db.apply_session_limits`` 가 만든 연결 인자로 붙으면 상한이 실제로 걸린다 (설계서 2026-12-21 3.1).

- 실행 상한을 넘는 ``pg_sleep`` 은 57014(query_canceled)로 끊긴다.
- 트랜잭션을 연 채 상한보다 오래 쉬면 서버가 연결을 끊는다.
- 음성 대조군: 상한 env 가 없으면 같은 ``pg_sleep`` 이 끝까지 돈다.
"""

from __future__ import annotations

import time

import pytest

from db import apply_session_limits
from foms.services.db_url_resolver import postgres_dbapi_connect, postgresql_connect_kwargs_from_url


def _connect(pg_admin_url, env):
    raw = pg_admin_url.set(drivername="postgresql").render_as_string(hide_password=False)
    kw = apply_session_limits(postgresql_connect_kwargs_from_url(raw), env)
    return postgres_dbapi_connect(kw)


def test_statement_timeout_cancels_long_pg_sleep(pg_admin_url) -> None:
    import psycopg

    conn = _connect(pg_admin_url, {"FOMS_DB_STATEMENT_TIMEOUT_MS": "200"})
    try:
        assert conn.execute("SHOW statement_timeout").fetchone()[0] == "200ms"
        started = time.monotonic()
        with pytest.raises(psycopg.errors.QueryCanceled) as caught:
            conn.execute("SELECT pg_sleep(3)")
        assert caught.value.sqlstate == "57014"
        assert time.monotonic() - started < 2.0
    finally:
        conn.close()


def test_no_limit_env_lets_pg_sleep_finish(pg_admin_url) -> None:
    """음성 대조군: 상한이 없으면 같은 연결 길로도 끊기지 않는다."""
    conn = _connect(pg_admin_url, {})
    try:
        assert conn.execute("SHOW statement_timeout").fetchone()[0] == "0"
        conn.execute("SELECT pg_sleep(0.5)")
    finally:
        conn.close()


def test_idle_in_transaction_timeout_closes_connection(pg_admin_url) -> None:
    import psycopg

    conn = _connect(pg_admin_url, {"FOMS_DB_IDLE_IN_TX_TIMEOUT_MS": "200"})
    try:
        assert conn.execute("SHOW idle_in_transaction_session_timeout").fetchone()[0] == "200ms"
        conn.execute("SELECT 1")  # 자동 커밋이 아니라 트랜잭션이 열린 채 남는다
        time.sleep(1.0)
        # PG16 은 25P03(IdleInTransactionSessionTimeout)을 먼저 돌려주고, PG17 은 끊긴 연결로 OperationalError 를 낸다.
        with pytest.raises((psycopg.OperationalError, psycopg.errors.IdleInTransactionSessionTimeout)):
            conn.execute("SELECT 1")
        assert conn.closed or conn.broken
    finally:
        conn.close()


def test_url_options_win_over_env_limit(pg_admin_url) -> None:
    """주소에 같은 설정이 있으면 주소 값이 이긴다(뒤에 붙은 -c 가 쓰인다)."""
    raw = pg_admin_url.set(drivername="postgresql").render_as_string(hide_password=False)
    kw = postgresql_connect_kwargs_from_url(raw)
    kw["options"] = "-c statement_timeout=7000"
    conn = postgres_dbapi_connect(apply_session_limits(kw, {"FOMS_DB_STATEMENT_TIMEOUT_MS": "200"}))
    try:
        assert conn.execute("SHOW statement_timeout").fetchone()[0] == "7s"
    finally:
        conn.close()


def test_relax_statement_timeout_lifts_only_current_transaction(pg_admin_url) -> None:
    """``relax_statement_timeout`` 은 그 트랜잭션 안에서만 상한을 풀고, 끝나면 같은 연결에 원래 상한이 돌아온다.

    연결을 하나만 두는 풀(pool_size=1)로 돌려 되돌린 뒤에도 같은 pid 인지 본다. 연결을 그때그때 새로 여는
    풀이면 새 연결이 원래 상한을 갖고 나와 SET LOCAL 이 새어도 초록이 된다. 끝은 rollback · commit 둘 다 본다
    (세션 SET 은 rollback 이면 사라지지만 commit 뒤에는 남으므로 commit 쪽이 SET LOCAL 을 가른다).
    """
    from sqlalchemy import create_engine, text
    from sqlalchemy.orm import Session

    from tests.support.operations_paths import relax_statement_timeout

    engine = create_engine(
        "postgresql+psycopg://",
        creator=lambda: _connect(pg_admin_url, {"FOMS_DB_STATEMENT_TIMEOUT_MS": "200"}),
        pool_size=1,
        max_overflow=0,
    )

    def pid_and_cap(session):
        row = session.execute(text("SELECT pg_backend_pid(), current_setting('statement_timeout')")).one()
        return row[0], row[1]

    try:
        with Session(engine) as session:
            first_pid, cap = pid_and_cap(session)
            assert cap == "200ms"
            for finish in ("rollback", "commit"):
                relax_statement_timeout(session)
                assert pid_and_cap(session) == (first_pid, "0")
                session.execute(text("SELECT pg_sleep(0.5)"))  # 200ms 상한이었다면 끊겼을 길이
                getattr(session, finish)()
                assert pid_and_cap(session) == (first_pid, "200ms"), finish

            # 음성 대조군: 세션 SET 은 commit 뒤에도 같은 연결에 남는다 — 위 시험이 이 차이를 잡는다.
            session.execute(text("SET statement_timeout = 0"))
            session.commit()
            assert pid_and_cap(session) == (first_pid, "0")
            session.execute(text("RESET statement_timeout"))
            session.commit()
    finally:
        engine.dispose()
