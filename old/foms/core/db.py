"""지금 요청의 DB 세션, 따로 커밋하는 짧은 세션, 서버 여러 대 가운데 한 곳만 일하게 하는 잠금."""

from __future__ import annotations

import logging
import threading
from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import text
from sqlalchemy.engine import Connection
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, scoped_session, sessionmaker

from db import Base, db_session, engine
from db import get_db as _get_db
from foms.core.company import current_company
from foms.platform.db_lock_timeout import is_lock_wait_timeout, lock_wait_timeout_payload
from wdcalculator_db import get_wdcalculator_db as _get_estimate_db

__all__ = [
    "Base",
    "db_session",
    "engine",
    "get_db",
    "get_estimate_db",
    "hold_lock",
    "is_lock_wait_timeout",
    "lock_wait_timeout_payload",
    "new_session",
]

logger = logging.getLogger(__name__)

#: 앞말 규칙에서 벗어난 옛 잠금 이름. 옛 서버와 새 서버가 함께 떠 있는 동안에도 서로 막으려면 글자까지 같아야 한다.
_ODD_LOCK_NAMES = {"naver_settle_sync": "foms.naver_settle_sync.run"}

_local_locks: dict[str, threading.Lock] = {}
_new_session = sessionmaker(bind=engine)


def get_db() -> scoped_session:
    """지금 요청의 DB 세션을 돌려준다.

    등록되지 않은 회사 번호면 세션을 내주지 않는다. 회사를 따로 넣지 않았으면 1번 회사로 본다.

    Raises:
        LookupError: 지금 회사가 등록되지 않은 번호일 때.
    """
    current_company()
    return _get_db()


def get_estimate_db() -> scoped_session:
    """견적 계산기 DB 의 세션을 돌려준다. 등록되지 않은 회사 번호면 `get_db` 처럼 내주지 않는다.

    Raises:
        LookupError: 지금 회사가 등록되지 않은 번호일 때.
    """
    current_company()
    return _get_estimate_db()


def new_session() -> Session:
    """지금 하는 저장과 따로 커밋하는 짧은 세션을 연다. 요청 밖에서 도는 일도 쓰고, 다 쓰면 부르는 쪽이 닫는다.

    Raises:
        LookupError: 지금 회사가 등록되지 않은 번호일 때.
    """
    current_company()
    return _new_session()


@contextmanager
def hold_lock(db: Session | scoped_session, name: str) -> Iterator[bool]:
    """`with` 안에 있는 동안 이름 붙은 잠금을 쥔다. 다른 곳이 이미 쥐고 있으면 기다리지 않는다.

    `db` 의 연결이 아니라 따로 연 연결로 쥐므로, 안에서 커밋해도 잠금이 풀리지 않는다.
    PostgreSQL 이 아니면 이 프로세스 안에서만 막는다.

    Args:
        db: 어느 DB 에 잠금을 걸지 알려 줄 세션.
        name: `foms:` 를 뺀 잠금 이름.

    Yields:
        잠금을 쥐었으면 True, 못 쥐었으면 False.
    """
    key = _ODD_LOCK_NAMES.get(name, f"foms:{name}")
    bind = db.get_bind()
    if bind.dialect.name != "postgresql":
        local = _local_locks.setdefault(key, threading.Lock())
        held = local.acquire(blocking=False)
        try:
            yield held
        finally:
            if held:
                local.release()
        return
    with bind.connect() as conn:
        held = _try_lock(conn, key)
        try:
            yield held
        finally:
            if held:
                _unlock(conn, key)


def _try_lock(conn: Connection, key: str) -> bool:
    """잠금을 쥐어 본다. 이 연결이 말없이 끊기면 서버가 2분쯤 뒤에 알아채고 잠금을 풀게 해 둔다."""
    conn.execute(text(
        "SELECT set_config('tcp_keepalives_idle', '60', false), "
        "set_config('tcp_keepalives_interval', '10', false), "
        "set_config('tcp_keepalives_count', '6', false)"
    ))
    held = bool(conn.execute(text("SELECT pg_try_advisory_lock(hashtext(:k))"), {"k": key}).scalar())
    conn.commit()  # 잠금은 커밋해도 남는다. 커밋하지 않으면 일하는 내내 트랜잭션이 열려 있게 된다.
    return held


def _unlock(conn: Connection, key: str) -> None:
    """잠금을 푼다. 풀지 못했으면 연결을 버린다. 잠금을 쥔 연결이 다시 쓰이면 다음 사람이 영영 못 쥔다."""
    try:
        released = bool(conn.execute(text("SELECT pg_advisory_unlock(hashtext(:k))"), {"k": key}).scalar())
        conn.commit()
    except SQLAlchemyError:
        logger.warning("잠금을 풀지 못해 연결을 버린다: %s", key, exc_info=True)
        conn.invalidate()
        return
    if not released:
        logger.warning("잠금이 이미 풀려 있어 연결을 버린다: %s", key)
        conn.invalidate()
