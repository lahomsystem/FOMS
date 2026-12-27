"""AS 사진을 올릴 때 주문마다 한 사람씩 들어오게 하는 PostgreSQL 잠금."""

from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.orm import Session


def hold_until_saved(db: Session, key: str) -> None:
    """``key`` 의 잠금을 잡을 때까지 기다린다. 저장하거나 되돌리면 저절로 풀린다."""
    db.execute(text("SELECT pg_advisory_xact_lock(hashtext(:k))"), {"k": key})
