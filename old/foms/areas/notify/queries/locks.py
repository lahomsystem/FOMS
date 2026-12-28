"""같은 일을 하는 요청이 겹치면 앞의 일이 끝날 때까지 기다리게 하는 잠금."""

from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.orm import Session


def wait_for_turn(db: Session, key: str) -> None:
    """같은 이름의 잠금을 쥔 트랜잭션이 끝날 때까지 기다렸다가 잠근다. 커밋하거나 되돌리면 풀린다.

    PostgreSQL 에서만 잠근다. 시험용 SQLite 에는 이 잠금이 없어 그냥 지나간다.
    """
    if db.get_bind().dialect.name == "postgresql":
        db.execute(text("SELECT pg_advisory_xact_lock(hashtext(:key))"), {"key": key})
