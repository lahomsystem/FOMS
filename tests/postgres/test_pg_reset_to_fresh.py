"""시험 파일이 끝날 때 데이터베이스를 처음 상태로 되돌리는 함수(``_reset_pg_database_to_fresh``)를 지킨다.

앞 파일이 남긴 줄 · 번호 · 바뀐 칸이 뒤에 도는 파일로 넘어가지 않는지, 연결을 닫지 않은 시험이 있으면
모르고 지나치지 않고 깨지는지를 진짜 PostgreSQL 에서 본다. 데이터베이스가 없으면 conftest 가 건너뛴다.
"""
from __future__ import annotations

import pytest
from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session

from models import Order, OrderEvent, User
from tests.postgres import conftest as lane
from tests.postgres.conftest import pg_engine as engine_of_another_folder
from tests.postgres.conftest import pg_test_database as database_of_another_folder

__all__ = ["database_of_another_folder", "engine_of_another_folder"]

SEEDED_TABLES = (
    "feature_cutover_fences",
    "security_signing_state",
    "auth_rate_key_state",
    "channel_inbound_key_state",
    "channel_create_flag",
)


def _counts(engine: Engine, tables: tuple[str, ...]) -> list[int]:
    with engine.connect() as conn:
        return [conn.execute(text(f'SELECT count(*) FROM "{table}"')).scalar() for table in tables]


def _add_order(engine: Engine, username: str) -> int:
    """외래 키로 이어진 줄까지 저장하고 주문 번호를 돌려준다."""
    with Session(engine) as session:
        user = User(username=username, password="not-a-real-hash", name="작업자", role="ADMIN")
        order = Order(
            received_date="2026-12-01", customer_name="홍길동", phone="010-0000-0000",
            address="서울", product="침대", status="RECEIVED", structured_data={},
        )
        session.add_all([user, order])
        session.flush()
        session.add(OrderEvent(order_id=order.id, event_type="RESET_TEST", created_by_user_id=user.id))
        session.commit()
        return order.id


def test_rows_ids_and_seeds_go_back_to_fresh(pg_engine: Engine) -> None:
    """줄은 비고, 번호는 1부터 다시 시작하고, 처음 자료 다섯 가지는 되살아난다."""
    lane._reset_pg_database_to_fresh(pg_engine)
    seeds = _counts(pg_engine, SEEDED_TABLES)
    assert all(seeds)
    assert [_add_order(pg_engine, "reset_a"), _add_order(pg_engine, "reset_b")] == [1, 2]
    with pg_engine.begin() as conn:
        conn.execute(text('DELETE FROM "channel_create_flag"'))

    lane._reset_pg_database_to_fresh(pg_engine)

    assert _counts(pg_engine, ("orders", "order_events", "users")) == [0, 0, 0]
    assert _counts(pg_engine, SEEDED_TABLES) == seeds
    assert _add_order(pg_engine, "reset_c") == 1


def test_folders_share_one_database(pg_test_database, database_of_another_folder, pg_engine, engine_of_another_folder):
    """다른 폴더가 준비물을 빌려 써도 데이터베이스는 하나다. 둘이면 파일이 끝나고 엉뚱한 쪽을 비운다."""
    assert database_of_another_folder == pg_test_database
    assert engine_of_another_folder is pg_engine is lane._ACTIVE_PG_ENGINE


def test_foreign_keys_work_again_after_reset(pg_engine: Engine) -> None:
    """비우는 동안 꺼 둔 외래 키 검사가 그 뒤에는 다시 켜져 있다."""
    lane._reset_pg_database_to_fresh(pg_engine)
    with pytest.raises(IntegrityError), Session(pg_engine) as session:
        session.add(OrderEvent(order_id=1, event_type="RESET_TEST", created_by_user_id=999))
        session.commit()


def test_changed_schema_is_rebuilt(pg_engine: Engine) -> None:
    """시험이 칸을 더한 채 끝나도 다음 파일은 처음 구조로 시작한다."""
    with pg_engine.begin() as conn:
        conn.execute(text("ALTER TABLE users ADD COLUMN reset_leftover text"))
    assert lane._schema_fingerprint(pg_engine) != lane._FRESH_SCHEMA

    lane._reset_pg_database_to_fresh(pg_engine)

    assert lane._schema_fingerprint(pg_engine) == lane._FRESH_SCHEMA
    assert all(_counts(pg_engine, SEEDED_TABLES))


def test_connection_left_open_fails_loudly(pg_engine: Engine) -> None:
    """읽기만 하고 닫지 않은 연결이 하나라도 있으면 비우지 않고 깨진다."""
    _add_order(pg_engine, "reset_open")
    left_open = pg_engine.connect()
    try:
        left_open.execute(text("SELECT count(*) FROM orders"))
        with pytest.raises(OperationalError, match="lock timeout"):
            lane._reset_pg_database_to_fresh(pg_engine, lock_timeout="200ms")
    finally:
        left_open.close()
    assert _counts(pg_engine, ("orders",)) == [1], "깨졌으면 아무것도 지우지 않아야 합니다"
