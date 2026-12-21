"""마이그레이션 연결의 시간 상한 도우미 (설계서 2026-12-21 railway-risk 2.3).

두 가지를 한곳에 둔다.

1. ``migration_connect_args`` · ``acquire_advisory_lock`` — ``migrations/env.py`` 가 쓰는 연결 설정.
   env.py 는 불러오는 순간 alembic 컨텍스트를 요구해 시험에서 import 할 수 없으므로, 시험이 직접
   부를 수 있게 이 파일에 둔다.
2. ``unbounded_autocommit_block`` · ``run_concurrently`` — ``CREATE INDEX CONCURRENTLY`` 같은
   트랜잭션 밖 DDL 묶음. 연결 ``options`` 로 준 짧은 상한(잠금 5초 · 실행 120초)을 이 묶음 안에서만
   넉넉한 상한(``FOMS_MIGRATION_UNBOUNDED_STATEMENT_TIMEOUT_MS``, 기본 30분, 0 이면 끝없음)으로
   바꾸고, 나오면 ``RESET`` 으로 ``options`` 값에 되돌린다.

왜 CONCURRENTLY 만 상한을 늘리는가: CONCURRENTLY 는 쓰기를 막지 않으니 오래 걸려도 된다. 다만 끝없이
두면 오래 열린 트랜잭션 하나에 배포가 무한정 묶이므로 30분에서 끊고 막은 쪽을 찍는다.
도중에 끊기면 INVALID 인덱스가 남는데, ``run_concurrently`` 는 만들기 전에 그 잔해를 지우고 만든 뒤
valid 인지 확인한다(``IF NOT EXISTS`` 가 잔해를 지나치지 않게).
"""
from __future__ import annotations

import os
import re
import time
from contextlib import contextmanager
from typing import Any, Callable, Iterator, Optional

from sqlalchemy import text
from sqlalchemy.engine import Connection
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError, SQLAlchemyError

LOCK_TIMEOUT_ENV = "FOMS_MIGRATION_LOCK_TIMEOUT_MS"
STATEMENT_TIMEOUT_ENV = "FOMS_MIGRATION_STATEMENT_TIMEOUT_MS"
LOCK_WAIT_ENV = "FOMS_ALEMBIC_LOCK_WAIT_SECONDS"
UNBOUNDED_STATEMENT_TIMEOUT_ENV = "FOMS_MIGRATION_UNBOUNDED_STATEMENT_TIMEOUT_MS"

DEFAULT_LOCK_TIMEOUT_MS = 5000
DEFAULT_STATEMENT_TIMEOUT_MS = 120000
DEFAULT_LOCK_WAIT_SECONDS = 600
DEFAULT_UNBOUNDED_STATEMENT_TIMEOUT_MS = 30 * 60 * 1000
LOCK_RETRY_INTERVAL_SECONDS = 2.0
LOCK_WAIT_LOG_INTERVAL_SECONDS = 30.0


class AdvisoryLockTimeout(RuntimeError):
    """마이그레이션 advisory lock 을 상한 안에 못 잡았다(다른 배포가 쥐고 있다)."""


def _env_int(name: str, default: int) -> int:
    """환경변수를 0 이상의 정수로 읽는다.

    Args:
        name: 환경변수 이름.
        default: 비었거나 숫자가 아니거나 음수일 때 쓸 값.

    Returns:
        읽은 정수(0 은 "상한 없음" 스위치로 그대로 돌려준다).
    """
    raw = (os.environ.get(name) or "").strip()
    if not raw:
        return default
    try:
        value = int(raw)
    except ValueError:
        print(f"[ALEMBIC] {name}={raw!r} 는 숫자가 아니라 기본값 {default} 를 쓴다.")
        return default
    return value if value >= 0 else default


def is_postgres_url(url: str) -> bool:
    """DSN 이 PostgreSQL 을 가리키는지.

    Args:
        url: SQLAlchemy DSN.

    Returns:
        backend 이름이 ``postgresql`` 이면 True. 파싱이 안 되면 False.
    """
    try:
        return make_url(url).get_backend_name() == "postgresql"
    except ArgumentError:
        return False


def _url_options(url: str) -> str:
    """DSN 쿼리의 ``options`` 값(없으면 빈 글).

    Args:
        url: SQLAlchemy DSN.

    Returns:
        ``?options=...`` 값. 여러 번 적혀 있으면 공백으로 잇는다.
    """
    try:
        raw = make_url(url).query.get("options")
    except ArgumentError:
        return ""
    if isinstance(raw, tuple):
        raw = " ".join(raw)
    return (raw or "").strip()


def merge_options(url: str, limits: str) -> dict[str, Any]:
    """상한 ``-c`` 글을 주소의 ``options`` 와 합친 ``connect_args`` 를 만든다(``db.apply_session_limits`` 와 같은 규칙).

    상한을 앞에, 주소 쪽을 뒤에 둔다 — 같은 설정이 겹치면 PostgreSQL 은 뒤의 ``-c`` 를 쓰므로 주소 쪽이 이긴다.
    ``connect_args`` 의 ``options`` 는 주소의 것을 통째로 덮으므로 합쳐서 넘겨야 주소 설정이 사라지지 않는다.

    Args:
        url: SQLAlchemy DSN.
        limits: ``-c 이름=값`` 을 공백으로 이은 글(비면 아무것도 안 더한다).

    Returns:
        ``{"options": ...}`` 또는 빈 dict(더할 상한이 없을 때 — 주소의 ``options`` 는 그대로 간다).
    """
    if not limits:
        return {}
    url_options = _url_options(url)
    return {"options": f"{limits} {url_options}" if url_options else limits}


def migration_connect_args(url: str) -> dict[str, Any]:
    """마이그레이션 연결에 줄 ``connect_args``.

    PostgreSQL 이면 libpq ``options`` 로 ``lock_timeout`` · ``statement_timeout`` 을 준다. ``SET`` 과
    달리 트랜잭션을 되돌려도 사라지지 않고, ``RESET`` 의 기준값이 된다. 값이 0 이면 그 상한은 주지
    않는다(끄는 스위치). 주소에 ``options`` 가 있으면 합친다. SQLite 등 다른 DB 는 빈 dict.

    Args:
        url: 마이그레이션이 붙을 DSN.

    Returns:
        엔진을 만들 때 ``connect_args`` 로 그대로 넘길 dict.
    """
    if not is_postgres_url(url):
        return {}
    parts = []
    lock_ms = _env_int(LOCK_TIMEOUT_ENV, DEFAULT_LOCK_TIMEOUT_MS)
    statement_ms = _env_int(STATEMENT_TIMEOUT_ENV, DEFAULT_STATEMENT_TIMEOUT_MS)
    if lock_ms > 0:
        parts.append(f"-c lock_timeout={lock_ms}")
    if statement_ms > 0:
        parts.append(f"-c statement_timeout={statement_ms}")
    return merge_options(url, " ".join(parts))


def lock_wait_seconds() -> int:
    """advisory lock 을 기다릴 상한(초). 0 이면 끝없이 기다린다(옛 동작).

    Returns:
        ``FOMS_ALEMBIC_LOCK_WAIT_SECONDS`` 값, 없으면 600.
    """
    return _env_int(LOCK_WAIT_ENV, DEFAULT_LOCK_WAIT_SECONDS)


def unbounded_timeout_ms() -> int:
    """CONCURRENTLY 묶음 안의 상한(밀리초). 0 이면 끝없이.

    Returns:
        ``FOMS_MIGRATION_UNBOUNDED_STATEMENT_TIMEOUT_MS`` 값, 없으면 30분.
    """
    return _env_int(UNBOUNDED_STATEMENT_TIMEOUT_ENV, DEFAULT_UNBOUNDED_STATEMENT_TIMEOUT_MS)


_HOLDER_SQL = text(
    "SELECT l.pid, a.application_name, a.state, "
    "       EXTRACT(EPOCH FROM now() - a.backend_start)::int AS conn_age, "
    "       EXTRACT(EPOCH FROM now() - a.query_start)::int AS query_age "
    "FROM pg_locks l LEFT JOIN pg_stat_activity a ON a.pid = l.pid "
    "WHERE l.locktype = 'advisory' AND l.granted "
    "  AND l.database = (SELECT oid FROM pg_database WHERE datname = current_database()) "
    "  AND ((l.classid::bigint << 32) | l.objid::bigint) = :lock_id"
)

# 이 DB 에서 표 잠금을 쥔 채 트랜잭션을 연 쪽(오래된 순). 실패 뒤에는 우리 쪽 대기가 끝나
# pg_blocking_pids 로는 못 찾으므로, 막을 수 있는 쪽 — 표 잠금을 쥔 열린 트랜잭션 — 을 보여 준다.
_BLOCKERS_SQL = text(
    "SELECT a.pid, a.application_name, "
    "       EXTRACT(EPOCH FROM now() - a.xact_start)::int AS xact_age, "
    "       EXTRACT(EPOCH FROM now() - a.query_start)::int AS query_age, "
    "       left(a.query, 100) AS query "
    "FROM pg_stat_activity a "
    "WHERE a.datname = current_database() AND a.pid <> pg_backend_pid() "
    "  AND a.xact_start IS NOT NULL "
    "  AND EXISTS (SELECT 1 FROM pg_locks l WHERE l.pid = a.pid AND l.granted AND l.locktype = 'relation') "
    "ORDER BY a.xact_start LIMIT 5"
)


def find_blockers(connection: Connection) -> list[tuple[int, str]]:
    """막고 있을 수 있는 쪽을 ``(pid, 한 줄 설명)`` 목록으로. 쿼리는 앞 100자만(개인정보가 섞일 수 있다).

    Args:
        connection: PostgreSQL 연결(자동 커밋이거나 오류 없는 상태).

    Returns:
        오래된 트랜잭션부터 최대 5개. 못 읽으면 ``(0, 까닭)`` 한 개.
    """
    try:
        rows = connection.execute(_BLOCKERS_SQL).all()
        if connection.in_transaction():
            connection.commit()
    except SQLAlchemyError as exc:
        return [(0, f"(막은 쪽을 읽지 못함: {exc.__class__.__name__})")]
    result = []
    for pid, app, xact_age, query_age, query in rows:
        snippet = " ".join((query or "").split())[:100]
        result.append((pid, f"pid={pid} app={app or '-'} 트랜잭션 나이={xact_age}초 쿼리 나이={query_age}초 쿼리={snippet!r}"))
    return result


def describe_blockers(connection: Connection, *, terminate_hint: bool = False) -> str:
    """``find_blockers`` 를 사람이 읽을 여러 줄 글로.

    Args:
        connection: PostgreSQL 연결.
        terminate_hint: True 면 pid 마다 ``SELECT pg_terminate_backend(<pid>)`` 안내를 붙인다.

    Returns:
        줄마다 한 연결. 없으면 그렇다고 적은 한 줄.
    """
    blockers = find_blockers(connection)
    if not blockers:
        return "  (표 잠금을 쥔 열린 트랜잭션이 없다 — 이미 끝났다)"
    lines = []
    for pid, line in blockers:
        hint = f" — 끊으려면 SELECT pg_terminate_backend({pid})" if terminate_hint and pid else ""
        lines.append(f"  {line}{hint}")
    return "\n".join(lines)


def describe_lock_holders(connection: Connection, lock_id: int) -> str:
    """advisory lock 을 쥔 연결을 사람이 읽을 한 줄로.

    Args:
        connection: PostgreSQL 연결.
        lock_id: 64비트 advisory lock 키(양수).

    Returns:
        ``pid=… app=… state=… 연결 나이=…초 마지막 쿼리=…초 전`` 들을 이은 글. 못 읽으면 그 까닭.
    """
    try:
        rows = connection.execute(_HOLDER_SQL, {"lock_id": lock_id}).all()
        connection.commit()
    except SQLAlchemyError as exc:
        return f"(쥔 쪽을 읽지 못함: {exc.__class__.__name__})"
    if not rows:
        return "(쥔 쪽이 방금 놓았다)"
    return "; ".join(
        f"pid={pid} app={app or '-'} state={state or '-'} 연결 나이={conn_age}초 마지막 쿼리={query_age}초 전"
        for pid, app, state, conn_age, query_age in rows
    )


def acquire_advisory_lock(
    connection: Connection,
    lock_id: int,
    *,
    wait_seconds: Optional[int] = None,
    sleep: Callable[[float], None] = time.sleep,
    clock: Callable[[], float] = time.monotonic,
) -> None:
    """세션 advisory lock 을 2초마다 ``pg_try_advisory_lock`` 으로 시도하고, 상한을 넘으면 실패한다(로그는 30초마다).

    세션 레벨이라 마이그레이션 안의 COMMIT(``autocommit_block``)을 넘어 유지된다.

    Args:
        connection: PostgreSQL 연결(락을 쥘 세션).
        lock_id: 64비트 advisory lock 키.
        wait_seconds: 기다릴 상한. None 이면 env 값, 0 이면 끝없이.
        sleep: 쉬는 함수(시험에서 바꿔 낀다).
        clock: 단조 시계(시험에서 바꿔 낀다).

    Raises:
        AdvisoryLockTimeout: 상한 안에 못 잡았다. 메시지에 쥔 쪽 pid · 나이를 담는다.
    """
    limit = lock_wait_seconds() if wait_seconds is None else wait_seconds
    started = clock()
    next_log = 0.0
    while True:
        got = connection.execute(text("SELECT pg_try_advisory_lock(:lock_id)"), {"lock_id": lock_id}).scalar()
        connection.commit()  # 시도 구문의 암묵 트랜잭션을 닫는다(세션 락은 남는다)
        if got:
            return
        elapsed = clock() - started
        if limit > 0 and elapsed >= limit:
            holders = describe_lock_holders(connection, lock_id)
            raise AdvisoryLockTimeout(
                f"[ALEMBIC] 마이그레이션 잠금을 {limit}초 안에 못 잡았다 — 쥔 쪽: {holders}"
            )
        wait = LOCK_RETRY_INTERVAL_SECONDS if limit <= 0 else min(LOCK_RETRY_INTERVAL_SECONDS, limit - elapsed)
        if elapsed >= next_log:  # 2초마다 시도하되 로그는 30초마다만
            print(f"[ALEMBIC] 마이그레이션 잠금을 다른 쪽이 쥐고 있다 — {int(elapsed)}초째 기다림")
            next_log = elapsed + LOCK_WAIT_LOG_INTERVAL_SECONDS
        sleep(max(wait, 0.0))


def _is_postgres_connection(connection: Connection) -> bool:
    """연결이 PostgreSQL 인지."""
    return connection.dialect.name == "postgresql"


@contextmanager
def unbounded_autocommit_block(op_module: Any = None) -> Iterator[Connection]:
    """``autocommit_block`` 안에서 두 상한을 넉넉한 상한(기본 30분)으로 바꾸고, 나오면 ``RESET`` 한다.

    SQL 오류로 나오면 막고 있을 수 있는 쪽 pid 와 ``pg_terminate_backend`` 안내를 찍고 그대로 올린다.

    Args:
        op_module: ``alembic.op`` (생략하면 불러온다). 시험에서 바꿔 끼울 수 있게 받는다.

    Yields:
        AUTOCOMMIT 상태의 마이그레이션 연결(``op.get_bind()`` 와 같은 것).
    """
    if op_module is None:
        from alembic import op as op_module
    with op_module.get_context().autocommit_block():
        bind = op_module.get_bind()
        postgres = _is_postgres_connection(bind)
        cap_ms = unbounded_timeout_ms()
        if postgres:
            bind.execute(text(f"SET lock_timeout = {cap_ms}"))
            bind.execute(text(f"SET statement_timeout = {cap_ms}"))
        failed = False
        try:
            yield bind
        except SQLAlchemyError:
            failed = True
            if postgres:
                _print_block_failure(bind, cap_ms)
            raise
        except BaseException:
            failed = True
            raise
        finally:
            if postgres:
                _reset_timeouts(bind, swallow=failed)


def _print_block_failure(bind: Connection, cap_ms: int) -> None:
    """CONCURRENTLY 묶음이 SQL 오류로 끝났을 때 막은 쪽과 빠져나갈 길을 찍는다.

    Args:
        bind: AUTOCOMMIT 연결(오류 뒤에도 쓸 수 있다).
        cap_ms: 이 묶음에 건 상한(밀리초, 0 은 끝없음).
    """
    cap = f"{cap_ms}ms" if cap_ms else "없음"
    print(
        f"[ALEMBIC] CONCURRENTLY 묶음이 실패했다(상한 {cap}). 늘리려면 web 서비스 env "
        f"{UNBOUNDED_STATEMENT_TIMEOUT_ENV} 를 올린다(0=끔). 막고 있을 수 있는 쪽:\n"
        + describe_blockers(bind, terminate_hint=True)
    )


def _reset_timeouts(bind: Connection, *, swallow: bool) -> None:
    """두 상한을 ``options`` 기준값으로 되돌린다.

    Args:
        bind: AUTOCOMMIT 연결.
        swallow: 본래 예외가 이미 올라가는 중이면 True — 그때는 RESET 실패가 그 예외를 가리지 않게 로그만 남긴다.
    """
    try:
        bind.execute(text("RESET lock_timeout"))
        bind.execute(text("RESET statement_timeout"))
    except SQLAlchemyError as exc:
        if not swallow:
            raise
        print(f"[ALEMBIC] 상한 RESET 실패(앞선 오류가 먼저다): {exc.__class__.__name__}: {exc}")


_IDENT = r'(?:"[^"]+"|[A-Za-z_][\w$]*)'
_CREATE_INDEX_RE = re.compile(r"^\s*CREATE\s+(?:UNIQUE\s+)?INDEX\b", re.I)
_CREATE_INDEX_NAME_RE = re.compile(
    r"^\s*CREATE\s+(?:UNIQUE\s+)?INDEX\s+CONCURRENTLY\s+(?:IF\s+NOT\s+EXISTS\s+)?"
    rf"(?!ON\b)({_IDENT}(?:\.{_IDENT})?)\s+ON\b",
    re.I,
)


def index_name_of(sql: str) -> Optional[str]:
    """``CREATE INDEX CONCURRENTLY`` 문에서 인덱스 이름(적힌 그대로)을 꺼낸다.

    Args:
        sql: DDL 한 문.

    Returns:
        인덱스 이름. ``CREATE INDEX`` 문이 아니면 None.

    Raises:
        ValueError: ``CREATE INDEX`` 인데 이름을 못 읽었다(이름 없는 인덱스는 잔해를 찾을 수 없다).
    """
    if not _CREATE_INDEX_RE.match(sql):
        return None
    found = _CREATE_INDEX_NAME_RE.match(sql)
    if not found:
        raise ValueError("CREATE INDEX CONCURRENTLY 에서 인덱스 이름을 못 읽었다 — 이름을 붙이거나 index_name= 으로 넘겨라")
    return found.group(1)


def index_validity(bind: Connection, name: str) -> Optional[bool]:
    """인덱스의 ``pg_index.indisvalid``.

    Args:
        bind: PostgreSQL 연결.
        name: 인덱스 이름(SQL 에 적는 모양 그대로 — 따옴표 · 스키마 붙여도 된다).

    Returns:
        True/False, 인덱스가 없으면 None.
    """
    return bind.execute(
        text("SELECT i.indisvalid FROM pg_index i WHERE i.indexrelid = to_regclass(:name)"), {"name": name}
    ).scalar()


def run_concurrently(sql: str, op_module: Any = None, *, index_name: Optional[str] = None) -> None:
    """``CONCURRENTLY`` DDL 한 문을 넉넉한 상한의 autocommit 묶음 안에서 돌린다.

    인덱스를 만드는 문이면 만들기 전에 같은 이름의 INVALID 잔해를 ``DROP INDEX CONCURRENTLY`` 로 지우고,
    만든 뒤 valid 가 아니면 예외로 배포를 멈춘다. 인덱스 이름은 ``CREATE INDEX`` 문에서 읽는다.

    Args:
        sql: 실행할 SQL(예 ``CREATE INDEX CONCURRENTLY IF NOT EXISTS ix ON t (c)``).
        op_module: ``alembic.op`` (생략하면 불러온다).
        index_name: 확인할 인덱스 이름. 비우면 ``sql`` 에서 읽는다(``REINDEX`` 등 다른 문에 확인을 걸 때 준다).

    Raises:
        RuntimeError: 만든 뒤에도 인덱스가 valid 가 아니다.
    """
    name = index_name or index_name_of(sql)
    with unbounded_autocommit_block(op_module) as bind:
        check = name is not None and _is_postgres_connection(bind)
        if check and index_validity(bind, name) is False:
            print(f"[ALEMBIC] 인덱스 {name} 이 INVALID 로 남아 있어 지우고 다시 만든다.")
            bind.execute(text(f"DROP INDEX CONCURRENTLY IF EXISTS {name}"))
        bind.execute(text(sql))
        if check and index_validity(bind, name) is not True:
            raise RuntimeError(f"[ALEMBIC] 인덱스 {name} 을 만든 뒤에도 valid 가 아니다 — 배포를 멈춘다.")
