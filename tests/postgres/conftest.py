"""PostgreSQL test-lane fixtures (PGTEST-00).

Opt-in real-PostgreSQL lane for the downstream concurrency / lock / SKIP LOCKED
packets. It is dormant unless ``FOMS_TEST_DATABASE_URL`` (or the ``PG*`` env
family) points at a *local* PostgreSQL admin database. When active it creates a
throwaway ``foms_test_<worker>_<uuid>`` database per pytest session, applies the
full app schema, and drops it on teardown.

Schema is applied with ``Base.metadata.create_all`` — not Alembic. Running
``alembic upgrade head`` against an empty database fails on the very first
migration (``aef164da4c43`` does ``add_column('orders')`` with no create-table
ancestor: the schema was historically bootstrapped via ``create_all`` + stamp,
so the migration chain is not runnable from scratch).

Safety: no credentials are hard-coded (the DSN comes from the environment), the
lane refuses any non-local host, and it refuses to CREATE/DROP any database
whose name is not prefixed ``foms_test_``. A stray Railway/production DSN
therefore fails immediately instead of touching a real database.
"""
from __future__ import annotations

import os
import uuid
from typing import Iterator

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.engine.url import URL
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import NullPool

from foms.services.db_url_resolver import PG_SQLALCHEMY_DRIVER, postgres_dbapi_connect

TEST_DB_PREFIX = "foms_test_"
LOCAL_HOSTS = frozenset({"localhost", "127.0.0.1", "::1"})

# Tracks the live session-scoped PG engine so the module-teardown reset below
# can no-op when the PG lane was never activated (pure/no-DSN test runs).
_ACTIVE_PG_ENGINE: Engine | None = None

# 갓 만든 시험 DB 의 스키마 지문(`_schema_fingerprint`). 시험 파일이 끝날 때마다 견준다.
_FRESH_SCHEMA: dict[str, str] | None = None

_SCHEMA_FINGERPRINT_SQL = (
    "SELECT 'col:' || table_name || '.' || column_name, concat_ws(' ', data_type, "
    "character_maximum_length, numeric_precision, numeric_scale, is_nullable, column_default) "
    "FROM information_schema.columns WHERE table_schema = 'public'",
    "SELECT 'idx:' || indexname, indexdef FROM pg_indexes WHERE schemaname = 'public'",
    "SELECT 'con:' || conrelid::regclass::text || '.' || conname, pg_get_constraintdef(oid) "
    "FROM pg_constraint WHERE connamespace = 'public'::regnamespace AND conrelid <> 0",
    "SELECT 'trg:' || tgrelid::regclass::text || '.' || tgname, "
    "tgenabled::text || pg_get_triggerdef(oid) FROM pg_trigger WHERE NOT tgisinternal",
    "SELECT 'fn:' || oid::regprocedure::text, md5(prosrc) FROM pg_proc "
    "WHERE pronamespace = 'public'::regnamespace",
)


class PgLaneSafetyError(RuntimeError):
    """Raised when the PG lane would touch a non-local host or non-test database."""


def assert_local_admin_url(raw_url: str) -> URL:
    """Parse an admin DSN and fail unless it targets a local PostgreSQL host.

    Args:
        raw_url: SQLAlchemy/libpq DSN taken from the environment.

    Returns:
        The parsed SQLAlchemy URL when the host is localhost/127.0.0.1/::1.

    Raises:
        PgLaneSafetyError: host is missing or is not a recognised local host.
    """
    url = make_url(raw_url)
    host = (url.host or "").strip().strip("[]").lower()
    if host not in LOCAL_HOSTS:
        raise PgLaneSafetyError(
            f"PostgreSQL test lane refuses non-local host {host!r}. "
            f"FOMS_TEST_DATABASE_URL host must be one of {sorted(LOCAL_HOSTS)} "
            "(guards against public/Railway databases)."
        )
    return url


def assert_test_db_name(name: str) -> str:
    """Fail unless a database name is a throwaway ``foms_test_`` database.

    Args:
        name: database name about to be CREATEd or DROPped.

    Returns:
        The validated name.

    Raises:
        PgLaneSafetyError: name does not start with ``foms_test_``.
    """
    if not name or not name.startswith(TEST_DB_PREFIX):
        raise PgLaneSafetyError(
            f"PostgreSQL test lane refuses to CREATE/DROP database {name!r}; "
            f"only {TEST_DB_PREFIX!r}-prefixed throwaway databases are allowed."
        )
    return name


def _admin_dsn_from_env() -> str | None:
    """Resolve the admin DSN from FOMS_TEST_DATABASE_URL or the PG* env family.

    Returns:
        A DSN string, or None when no PostgreSQL env is configured (lane skips).
    """
    dsn = os.environ.get("FOMS_TEST_DATABASE_URL", "").strip()
    if dsn:
        return dsn
    host = os.environ.get("PGHOST", "").strip()
    if not host:
        return None
    user = os.environ.get("PGUSER", "postgres")
    password = os.environ.get("PGPASSWORD", "")
    port = os.environ.get("PGPORT", "5432")
    dbname = os.environ.get("PGDATABASE", "postgres")
    auth = user if not password else f"{user}:{password}"
    return f"postgresql://{auth}@{host}:{port}/{dbname}"


def _raw_connect(url: URL, dbname: str):
    """Open an autocommit-capable DBAPI connection for CREATE/DROP DATABASE.

    Args:
        url: validated local admin URL (host/port/credentials source).
        dbname: database to connect to (e.g. the ``postgres`` maintenance DB).

    Returns:
        A live DBAPI connection from the canonical driver (caller owns closing it).
    """
    return postgres_dbapi_connect(
        {
            "host": url.host,
            "port": url.port or 5432,
            "user": url.username,
            "password": url.password,
            "dbname": dbname,
            "client_encoding": "UTF8",
        }
    )


@pytest.fixture(scope="session")
def pg_admin_url() -> URL:
    """Session admin URL, or skip when the PG lane is not configured.

    Returns:
        Validated local admin URL.

    Raises:
        PgLaneSafetyError: configured DSN targets a non-local host.
    """
    dsn = _admin_dsn_from_env()
    if not dsn:
        pytest.skip("FOMS_TEST_DATABASE_URL not set; PostgreSQL lane is opt-in")
    return assert_local_admin_url(dsn)


def _schema_fingerprint(engine: Engine) -> dict[str, str]:
    """public 스키마의 칸 · 색인 · 제약 · 트리거 · 함수를 {이름: 정의} 로 돌려준다."""
    with engine.connect() as conn:
        return {name: definition for sql in _SCHEMA_FINGERPRINT_SQL
                for name, definition in conn.execute(text(sql)).all()}


@pytest.fixture(scope="session")
def pg_test_database(pg_admin_url: URL) -> Iterator[URL]:
    """Create a throwaway ``foms_test_*`` database, apply schema, drop on teardown.

    xdist-safe: the database name embeds ``PYTEST_XDIST_WORKER`` so parallel
    workers never share a database.

    Yields:
        A ``postgresql+<PG_SQLALCHEMY_DRIVER>`` URL for the per-session test database.
    """
    worker = os.environ.get("PYTEST_XDIST_WORKER", "main")
    db_name = assert_test_db_name(f"{TEST_DB_PREFIX}{worker}_{uuid.uuid4().hex[:12]}")
    admin_dbname = pg_admin_url.database or "postgres"

    conn = _raw_connect(pg_admin_url, admin_dbname)
    conn.autocommit = True
    try:
        with conn.cursor() as cur:
            cur.execute(f'CREATE DATABASE "{db_name}"')
    finally:
        conn.close()

    test_url = pg_admin_url.set(drivername=f"postgresql+{PG_SQLALCHEMY_DRIVER}", database=db_name)

    engine = create_engine(test_url, connect_args={"client_encoding": "utf8"})
    try:
        # Import app so every model module is registered on Base.metadata before
        # create_all (cached no-op when the root conftest already imported it).
        import app  # noqa: F401
        from db import Base

        Base.metadata.create_all(bind=engine)
        global _FRESH_SCHEMA
        _FRESH_SCHEMA = _schema_fingerprint(engine)
    finally:
        engine.dispose()

    try:
        yield test_url
    finally:
        assert_test_db_name(db_name)  # defense in depth before DROP
        conn = _raw_connect(pg_admin_url, admin_dbname)
        conn.autocommit = True
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
                    "WHERE datname = %s AND pid <> pg_backend_pid()",
                    (db_name,),
                )
                cur.execute(f'DROP DATABASE IF EXISTS "{db_name}"')
        finally:
            conn.close()


@pytest.fixture(scope="session")
def pg_engine(pg_test_database: URL):
    """Session-scoped engine on the test database.

    Concurrency tests that need multiple committing transactions should use this
    engine directly (open several connections). Disposed before the database is
    dropped.

    Yields:
        A SQLAlchemy Engine bound to the throwaway test database.
    """
    global _ACTIVE_PG_ENGINE
    # NullPool: conn.close() 가 실제로 커넥션을 닫아 세션 advisory lock/idle tx 가
    # 풀 반납 후에도 잔존해 후속 테스트를 무한 블록시키는 leak 계급을 원천 차단한다
    # (localhost 재접속 비용은 테스트 lane 에서 무시 가능).
    engine = create_engine(
        pg_test_database,
        connect_args={"client_encoding": "utf8"},
        poolclass=NullPool,
    )
    _ACTIVE_PG_ENGINE = engine
    try:
        yield engine
    finally:
        _ACTIVE_PG_ENGINE = None
        engine.dispose()


@pytest.fixture
def pg_session(pg_engine) -> Iterator[Session]:
    """Per-test ORM session wrapped in a transaction that always rolls back.

    Suitable for single-connection tests. Multi-session concurrency tests should
    use ``pg_engine`` directly, since a rolled-back transaction cannot model
    cross-session SKIP LOCKED / FOR UPDATE contention.

    Yields:
        A SQLAlchemy Session; its transaction is rolled back on teardown.
    """
    connection = pg_engine.connect()
    trans = connection.begin()
    session_local = sessionmaker(bind=connection)
    session = session_local()
    try:
        yield session
    finally:
        session.close()
        if trans.is_active:
            trans.rollback()
        connection.close()


def _reset_pg_database_to_fresh(engine: Engine) -> None:
    """Truncate every app table and re-run bootstrap seeds (restores create_all state).

    Root cause this guards against: ``pg_engine`` is session-scoped, and
    concurrency tests (FOR UPDATE / SKIP LOCKED) commit real rows through it
    directly — bypassing the per-test rollback that ``pg_session`` provides.
    Because that engine spans every test module in the suite, an uncleaned
    commit from one module leaks into every module that runs after it (e.g.
    FK RESTRICT violations in later modules), even though each module is
    green when run in isolation. Truncating + reseeding after each module
    reproduces the isolated-run baseline for every module that follows.

    스키마도 같다. 마이그레이션을 이 DB 에 직접 돌리는 시험이 칸 폭이나 색인을 바꾼 채 끝나면,
    그 뒤에 도는 파일이 순서에 따라 깨진다(2026-12-23 test_startup_schema 가 전화 칸을 20자로
    남겨, 나눠 돌린 CI 에서 test_open_order_lookup_pg 가 깨졌다). 바뀌었으면 처음부터 다시 만든다.

    Args:
        engine: the live session-scoped PG engine, already pointed at the
            throwaway ``foms_test_*`` database created by ``pg_test_database``.

    Raises:
        Exception: any TRUNCATE/seed failure propagates unchanged (no
            swallow) — a stuck lock or seed error must fail loud rather than
            leave the database in a half-reset state for the next module.
    """
    import app  # noqa: F401  (ensure every model module is registered on Base.metadata)
    from db import Base
    from models import (
        AUTH_RATE_KEY_STATE_SEED_SQL,
        CHANNEL_CREATE_FLAG_SEED_SQL,
        CHANNEL_INBOUND_KEY_STATE_SEED_SQL,
        FEATURE_CUTOVER_FENCE_SEED_SQL,
        SECURITY_SIGNING_STATE_SEED_SQL,
    )

    if _schema_fingerprint(engine) != _FRESH_SCHEMA:
        with engine.begin() as conn:
            conn.execute(text("SET LOCAL lock_timeout = '30s'"))
            conn.execute(text("DROP SCHEMA public CASCADE"))
            conn.execute(text("CREATE SCHEMA public"))
        Base.metadata.create_all(bind=engine)

    table_names = sorted(Base.metadata.tables.keys())
    quoted_tables = ", ".join(f'"{name}"' for name in table_names)

    with engine.begin() as conn:
        # Loud failure instead of a silently hung test run if a leaked
        # connection from an earlier test still holds a lock on any table.
        conn.execute(text("SET LOCAL lock_timeout = '30s'"))
        # Single statement over every table: CASCADE is redundant here (every
        # FK target is already listed) but harmless, so it stays for safety.
        # RESTART IDENTITY: 격리 단독 실행(fresh create_all, 시퀀스 1부터)과 동일
        # 조건 재현 — 시퀀스가 이어지면 id 가정 테스트가 순서 의존으로 갈린다.
        conn.execute(text(f"TRUNCATE TABLE {quoted_tables} RESTART IDENTITY CASCADE"))
        for seed_sql in (
            FEATURE_CUTOVER_FENCE_SEED_SQL,
            SECURITY_SIGNING_STATE_SEED_SQL,
            AUTH_RATE_KEY_STATE_SEED_SQL,
            CHANNEL_INBOUND_KEY_STATE_SEED_SQL,
            CHANNEL_CREATE_FLAG_SEED_SQL,
        ):
            conn.execute(text(seed_sql))


@pytest.fixture(autouse=True, scope="module")
def _pg_module_data_reset() -> Iterator[None]:
    """Reset the PG test database to a fresh state after each test module.

    Only ``pg_session`` (per-test rollback) is safe against pollution on its
    own; tests that use ``pg_engine`` directly for multi-connection
    concurrency coverage commit real rows that would otherwise persist for
    the rest of the (session-scoped) pytest run and leak into unrelated
    modules. No-op when the PG lane was never activated in this session (pure
    /no-DSN test runs never create ``_ACTIVE_PG_ENGINE``), so this fixture is
    safe to run unconditionally as autouse.

    Yields:
        None; the reset happens on teardown, after the module's tests ran.
    """
    yield
    engine = _ACTIVE_PG_ENGINE
    if engine is None:
        return
    _reset_pg_database_to_fresh(engine)
