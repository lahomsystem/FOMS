"""SQL 를 들여다보는 시험 도우미 — 본문이 같던 복사본을 한 곳으로 모았다."""

from __future__ import annotations

from sqlalchemy import event, text
from sqlalchemy.engine import Connection

from db import db_session


def count_statements(fn):
    seen = []
    engine = db_session.get_bind()

    def count(*_args):
        seen.append(1)

    event.listen(engine, "before_cursor_execute", count)
    try:
        fn()
    finally:
        event.remove(engine, "before_cursor_execute", count)
    return len(seen)


def orders_index_definitions(conn: Connection) -> dict[str, str]:
    rows = conn.execute(text(
        "SELECT c.relname, pg_get_indexdef(i.indexrelid) FROM pg_index i "
        "JOIN pg_class c ON c.oid = i.indexrelid WHERE i.indrelid = 'orders'::regclass"
    )).all()
    return {name: definition for name, definition in rows}
