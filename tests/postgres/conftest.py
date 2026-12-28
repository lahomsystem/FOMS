"""PostgreSQL test-lane fixtures (PGTEST-00).

Real-PostgreSQL lane for the downstream concurrency / lock / SKIP LOCKED packets.
The server is the *local* one that ``FOMS_TEST_DATABASE_URL`` (or the ``PG*`` env
family) points at. When neither is set on a Windows PC, the lane starts its own
PostgreSQL 17 (``tools/harness/pg_test_server.py``); GitHub always sets the DSN.
Without a server the tests skip, and pytest says how many at the end
(``tests/_pg_lane_notice.py``). ``FOMS_PG_LANE=off`` turns the local server off.

The lane creates a throwaway ``foms_test_<worker>_<uuid>`` database per pytest session, applies the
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
from tests import _pg_lane_notice
from tools.harness import pg_test_server

TEST_DB_PREFIX = "foms_test_"
LOCAL_HOSTS = frozenset({"localhost", "127.0.0.1", "::1"})

# 이 프로세스가 만든 시험용 데이터베이스의 주소와 엔진. PostgreSQL 을 쓴 적이 없으면 비어 있다.
# 다른 폴더의 conftest 가 아래 fixture 를 가져다 쓰면 pytest 는 그 폴더 몫으로 한 번 더 부른다. 그때마다 새로
# 만들면 파일이 끝나고 비우는 곳이 방금 쓴 곳과 달라져, 남은 줄이 다음 파일로 넘어간다. 그래서 하나를 함께 쓴다.
_ACTIVE_PG_URL: URL | None = None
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


def _admin_dsn_from_env(start_server: bool = False) -> str | None:
    """Resolve the admin DSN from FOMS_TEST_DATABASE_URL or the PG* env family.

    Args:
        start_server: with no DSN configured, ask ``pg_test_server`` for the PC's own
            test server. Only this lane does. ``tests/support/scratch_db_session.py``
            leaves it off, so its users stay on SQLite exactly as on GitHub.

    Returns:
        A DSN string, or None when there is no PostgreSQL to use (lane skips).
    """
    dsn = os.environ.get("FOMS_TEST_DATABASE_URL", "").strip()
    if dsn:
        return dsn
    host = os.environ.get("PGHOST", "").strip()
    if not host:
        return pg_test_server.ask_once().dsn if start_server else None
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
    dsn = _admin_dsn_from_env(start_server=True)
    if not dsn:
        answer = pg_test_server.ask_once()
        pytest.skip(_pg_lane_notice.skip_text(answer.state, answer.reason))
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
    global _ACTIVE_PG_URL
    if _ACTIVE_PG_URL is not None:
        yield _ACTIVE_PG_URL
        return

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

    _ACTIVE_PG_URL = test_url
    try:
        yield test_url
    finally:
        _ACTIVE_PG_URL = None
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
    if _ACTIVE_PG_ENGINE is not None:
        yield _ACTIVE_PG_ENGINE
        return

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


def _reset_pg_database_to_fresh(engine: Engine, lock_timeout: str = "30s") -> None:
    """Empty every app table and re-run bootstrap seeds (restores create_all state).

    Root cause this guards against: ``pg_engine`` is session-scoped, and
    concurrency tests (FOR UPDATE / SKIP LOCKED) commit real rows through it
    directly — bypassing the per-test rollback that ``pg_session`` provides.
    Because that engine spans every test module in the suite, an uncleaned
    commit from one module leaks into every module that runs after it (e.g.
    FK RESTRICT violations in later modules), even though each module is
    green when run in isolation. Emptying + reseeding after each module
    reproduces the isolated-run baseline for every module that follows.

    스키마도 같다. 마이그레이션을 이 DB 에 직접 돌리는 시험이 칸 폭이나 색인을 바꾼 채 끝나면,
    그 뒤에 도는 파일이 순서에 따라 깨진다(2026-12-23 test_startup_schema 가 전화 칸을 20자로
    남겨, 나눠 돌린 CI 에서 test_open_order_lookup_pg 가 깨졌다). 바뀌었으면 처음부터 다시 만든다.

    비우기 전에 표를 모두 잠근다. 연결을 닫지 않은 시험이 있으면 여기서 크게 깨진다. 잠그지 않고
    지우기만 하면 그런 시험을 모르고 지나친다. TRUNCATE 를 쓰지 않는 까닭은 느려서다. 표 112개를
    비우는 데 한 번에 3~4초가 걸리는데, 시험 파일 하나가 쓰는 표는 몇 개뿐이라 줄이 있는 표만
    지우면 0.4초쯤이면 된다.

    Args:
        engine: the live session-scoped PG engine, already pointed at the
            throwaway ``foms_test_*`` database created by ``pg_test_database``.
        lock_timeout: how long to wait for the table locks. Only the test of
            this function passes a shorter one.

    Raises:
        Exception: any lock/DELETE/seed failure propagates unchanged (no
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
            conn.execute(text(f"SET LOCAL lock_timeout = '{lock_timeout}'"))
            conn.execute(text("DROP SCHEMA public CASCADE"))
            conn.execute(text("CREATE SCHEMA public"))
        Base.metadata.create_all(bind=engine)

    table_names = sorted(Base.metadata.tables.keys())
    quoted_tables = ", ".join(f'"{name}"' for name in table_names)
    find_used_tables = " UNION ALL ".join(
        f"SELECT '{name}' WHERE EXISTS (SELECT 1 FROM \"{name}\")" for name in table_names
    )

    with engine.begin() as conn:
        # Loud failure instead of a silently hung test run if a leaked
        # connection from an earlier test still holds a lock on any table.
        conn.execute(text(f"SET LOCAL lock_timeout = '{lock_timeout}'"))
        conn.execute(text(f"LOCK TABLE {quoted_tables} IN ACCESS EXCLUSIVE MODE"))
        used_tables = [row[0] for row in conn.execute(text(find_used_tables))]
        # replica: 외래 키와 트리거를 잠시 꺼서 지우는 차례를 따지지 않는다(이 트랜잭션 안에서만).
        conn.execute(text("SET LOCAL session_replication_role = replica"))
        for name in used_tables:
            conn.execute(text(f'DELETE FROM "{name}"'))
        # 번호를 처음으로: 이어지면 id 를 가정하는 시험이 도는 순서에 따라 갈린다.
        conn.execute(text(
            "SELECT setval(format('%I.%I', schemaname, sequencename)::regclass, start_value, false) "
            "FROM pg_sequences WHERE schemaname = 'public' AND last_value IS NOT NULL"
        ))
        conn.execute(text("SET LOCAL session_replication_role = origin"))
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
