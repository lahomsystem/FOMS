"""정산 동기화 동시 실행 잠금 (M1 — 같은 날짜 행이 두 벌 들어가는 것을 막는다).

:func:`~foms.services.integrations.naver_commerce.settle_sync.run_settle_sync` 는 같은 날짜의 행을
지우고 다시 넣는다(파티션 통째 교체). 새벽 루프(RQ 밖)와 화면의 [지금 동기화](RQ 안)가 겹치면 두
실행이 서로의 삭제를 못 보고 각자 넣어 금액이 두 배로 보인다. 고유 제약으로는 막을 수 없는 구조
(날짜별 여러 행이 정상)라 **실행 전체를 한 번에 하나만** 돌린다.

**세션 잠금을 따로 연 연결로 잡는 까닭**: 실행은 창마다 ``commit`` 한다. 트랜잭션 잠금
(``pg_try_advisory_xact_lock``)은 첫 커밋에서 풀려 뒤 창을 지키지 못한다. 일하는 세션의 연결로
세션 잠금을 잡아도 커밋 뒤 연결이 풀로 돌아갔다가 다른 연결로 바뀔 수 있어, 푸는 쪽이 엉뚱한
연결에 ``unlock`` 을 보내게 된다. 그래서 잠금 전용 연결 하나를 열어 실행이 끝날 때까지 쥔다.
연결이 끊기면(프로세스가 죽어도) 서버가 잠금을 푼다.
"""

from __future__ import annotations

import logging
import threading
from contextlib import contextmanager
from typing import Any, Iterator

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)

#: 정산 동기화 한 번에 하나만 돌리는 잠금 이름(``hashtext`` 로 숫자 열쇠가 된다).
SETTLE_SYNC_LOCK_KEY = "foms.naver_settle_sync.run"

_LOCAL_LOCKS: dict[str, threading.Lock] = {}
_LOCAL_LOCKS_GUARD = threading.Lock()


@contextmanager
def settle_sync_lock(session: Session, key: str = SETTLE_SYNC_LOCK_KEY) -> Iterator[bool]:
    """정산 동기화 잠금 — 잡았으면 True 를 내고, 나갈 때 푼다. 못 잡으면 False 를 내고 기다리지 않는다.

    PostgreSQL 이 아니면(시험 · 로컬 SQLite) 프로세스 안 잠금이다.

    Args:
        session: 일하는 DB 세션(어느 DB 인지만 읽는다 — 이 세션의 연결은 쓰지 않는다).
        key: 잠금 이름.

    Yields:
        잠금을 잡았으면 True.
    """
    bind = session.get_bind()
    engine = getattr(bind, "engine", bind)
    if engine.dialect.name != "postgresql":
        with _LOCAL_LOCKS_GUARD:
            local = _LOCAL_LOCKS.setdefault(key, threading.Lock())
        got = local.acquire(blocking=False)
        try:
            yield got
        finally:
            if got:
                local.release()
        return
    with engine.connect() as conn:
        got = bool(conn.execute(text("SELECT pg_try_advisory_lock(hashtext(:k))"), {"k": key}).scalar())
        conn.commit()  # 세션 잠금은 트랜잭션을 닫아도 남는다 — 'idle in transaction' 으로 두지 않는다
        try:
            yield got
        finally:
            if got:
                _unlock(conn, key)


def _unlock(conn: Any, key: str) -> None:
    """잠금을 푼다. 풀지 못하면 그 연결을 버린다 — 잠금을 쥔 연결이 풀로 돌아가면 다음 실행이 못 잡는다."""
    try:
        released = bool(conn.execute(text("SELECT pg_advisory_unlock(hashtext(:k))"), {"k": key}).scalar())
        conn.commit()
    except SQLAlchemyError:
        logger.warning("[NAVER][정산] 동기화 잠금 풀기 실패 — 연결을 버린다", exc_info=True)
        conn.invalidate()
        return
    if not released:
        logger.warning("[NAVER][정산] 동기화 잠금이 이미 풀려 있었다 — 연결을 버린다")
        conn.invalidate()
