"""PG 스키마 조회 — 본문이 같던 `_columns` 복사본을 한 곳으로 모았다."""

from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.engine import Connection


def table_columns(conn: Connection, table: str) -> set[str]:
    """information_schema 에서 table 의 칼럼 이름 집합."""
    rows = conn.execute(
        text("SELECT column_name FROM information_schema.columns WHERE table_name = :t"),
        {"t": table},
    ).fetchall()
    return {r[0] for r in rows}
