"""PG 마이그레이션 시험 도우미 — 두 시험 파일의 같은 복사본(`_index_columns` · `migration_conn`)을 모았다."""

from __future__ import annotations

from typing import Iterator

import pytest
from sqlalchemy import text


def index_columns(conn, index_name: str) -> list[str]:
    """인덱스가 실제로 덮는 컬럼을 **순서대로** 돌려준다(순서가 다르면 다른 인덱스다)."""
    rows = conn.execute(text("""
        SELECT a.attname
        FROM pg_index i
        JOIN pg_class c ON c.oid = i.indexrelid
        JOIN pg_attribute a ON a.attrelid = i.indrelid AND a.attnum = ANY(i.indkey)
        WHERE c.relname = :n
        ORDER BY array_position(i.indkey, a.attnum)
    """), {"n": index_name}).fetchall()
    return [row[0] for row in rows]


def make_migration_conn(table: str):
    """``table`` 이 없는 baseline 에서 시작하는 DDL 전용 커넥션 fixture 를 만든다(항상 rollback — 스키마 무오염).

    PostgreSQL 은 DDL 도 트랜잭션이라 rollback 하나로 원상복구된다. 수동 복원 코드를 두면
    그 코드가 틀렸을 때 다른 모듈의 스키마를 조용히 망친다(테스트 순서 의존 사고).
    시험 파일에서 ``migration_conn = make_migration_conn(TABLE)`` 로 쓴다.
    """

    @pytest.fixture
    def migration_conn(pg_engine) -> Iterator:
        connection = pg_engine.connect()
        trans = connection.begin()
        connection.execute(text("SET LOCAL lock_timeout = '10s'"))
        try:
            connection.execute(text(f"DROP TABLE IF EXISTS {table}"))
            yield connection
        finally:
            if trans.is_active:
                trans.rollback()
            connection.close()

    return migration_conn
