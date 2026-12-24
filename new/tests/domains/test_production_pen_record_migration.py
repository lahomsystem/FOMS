"""생산 도면 펜 기록 — 마이그레이션 SQLite 왕복(prodpen_01_pen_record · prodpen_02_per_person).

``test_production_pen_record_base.py`` 가 500줄을 넘어 나눴다(설계서 2026-12-19 태블릿 펜 §9 2단계). PG 왕복은
``tests/postgres/test_production_pen_record_pg.py``. 이름은 모두 지어낸 값이다(김재단 · 정하늘).

되돌리면 실패: 머리가 둘 · prodpen_01 이 칸 · 제약을 못 만듦/못 지움 · prodpen_02 가 주인 없는 줄을 남김 · 되돌릴 때 도면마다 두 줄이 남음.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.operations import Operations
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, inspect, text

from db import Base
from models import ProductionDrawingNote

ROOT = Path(__file__).resolve().parents[2]
MIGRATION = ROOT / "migrations" / "versions" / "prodpen_01_pen_record.py"


# --------------------------------------------------------------------------- #
# 마이그레이션 prodpen_01_pen_record(SQLite 왕복 — PG 는 tests/postgres)
# --------------------------------------------------------------------------- #
def _migration():
    spec = importlib.util.spec_from_file_location("prodpen_01_unit", MIGRATION)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_migration_is_the_single_head_on_basic_parts():
    module = _migration()
    assert (module.revision, module.down_revision) == ("prodpen_01_pen_record", "prodpart_03_basic_parts")
    script = ScriptDirectory.from_config(Config(str(ROOT / "alembic.ini")))
    heads = script.get_heads()
    assert len(heads) == 1
    assert "prodpen_01_pen_record" in {r.revision for r in script.iterate_revisions(heads[0], "base")}
    assert module.UNIQUE == "uq_production_drawing_notes_order_key" and module.TABLE == ProductionDrawingNote.__tablename__


def test_migration_round_trip_on_sqlite():
    module = _migration()
    engine = create_engine("sqlite://")
    with engine.begin() as conn, Operations.context(MigrationContext.configure(conn)):
        for name in ("users", "orders", "order_attachments"):
            Base.metadata.tables[name].create(conn)
        conn.execute(text("ALTER TABLE users DROP COLUMN production_pen_write"))
        conn.execute(text("ALTER TABLE users DROP COLUMN production_pen_first"))
        before = {c["name"] for c in inspect(conn).get_columns("users")}
        module.upgrade()
        assert {c["name"] for c in inspect(conn).get_columns("users")} == before | {"production_pen_write", "production_pen_first"}
        model_cols = {c.name for c in ProductionDrawingNote.__table__.columns} - {"owner_user_id", "owner_name"}  # prodpen_02 몫
        assert {c["name"] for c in inspect(conn).get_columns("production_drawing_notes")} == model_cols
        assert [u["column_names"] for u in inspect(conn).get_unique_constraints("production_drawing_notes")] == [
            ["order_id", "drawing_key"]]
        module.downgrade()
        assert "production_drawing_notes" not in inspect(conn).get_table_names()
        assert {c["name"] for c in inspect(conn).get_columns("users")} == before


def test_prodpen_02_round_trip_on_sqlite():
    """사람마다 한 줄(prodpen_02_per_person) — SQLite 에서도 칸 · 제약이 오가고, 되돌리면 도면마다 가장 늦은 한 줄만 남는다."""
    first = _migration()
    spec = importlib.util.spec_from_file_location("prodpen_02_unit", ROOT / "migrations" / "versions" / "prodpen_02_per_person.py")
    second = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(second)
    assert (second.revision, second.down_revision) == ("prodpen_02_per_person", "searchtext_00")
    engine = create_engine("sqlite://")
    with engine.begin() as conn, Operations.context(MigrationContext.configure(conn)):
        # SQLite batch 는 FK 가 가리키는 표를 모두 읽는다 — 이 표 말고는 모델 그대로 만든다.
        Base.metadata.create_all(conn, tables=[t for t in Base.metadata.sorted_tables if t.name != "production_drawing_notes"])
        conn.execute(text("ALTER TABLE users DROP COLUMN production_pen_write"))
        conn.execute(text("ALTER TABLE users DROP COLUMN production_pen_first"))
        first.upgrade()
        # 칸 기본값(파이썬 쪽)이 채워지도록 표 객체로 넣는다.
        conn.execute(Base.metadata.tables["users"].insert(), [
            {"id": 1, "username": "a", "password": "x", "name": "가", "role": "STAFF"},
            {"id": 2, "username": "b", "password": "x", "name": "나", "role": "STAFF"}])
        conn.execute(Base.metadata.tables["orders"].insert(), [
            {"id": 1, "received_date": "2026-12-19", "customer_name": "정하늘", "phone": "010", "address": "가짜시", "product": "장"}])

        def insert(key: str, upd: int | None, crt: int | None, name: str | None = None) -> None:
            conn.execute(text("INSERT INTO production_drawing_notes (order_id, drawing_key, objects, base_w, base_h, "
                              "updated_by_user_id, updated_by_name, created_by_user_id) VALUES (1, :k, '[]', 1, 1, :u, :n, :c)"),
                         {"k": key, "u": upd, "c": crt, "n": name})

        insert("a", 1, 2, "김재단")
        insert("b", None, 2)
        insert("c", None, None)  # 주인을 알 수 없는 줄
        second.upgrade()
        assert [tuple(r) for r in conn.execute(text(
            "SELECT drawing_key, owner_user_id, owner_name FROM production_drawing_notes ORDER BY id"))] == [
            ("a", 1, "김재단"), ("b", 2, None)]
        assert [u["column_names"] for u in inspect(conn).get_unique_constraints("production_drawing_notes")] == [
            ["order_id", "drawing_key", "owner_user_id"]]
        conn.execute(text("INSERT INTO production_drawing_notes (order_id, drawing_key, objects, base_w, base_h, owner_user_id, "
                          "updated_at) VALUES (1, 'a', '[]', 1, 1, 2, '2099-01-01 00:00:00')"))
        second.downgrade()
        assert [tuple(r) for r in conn.execute(text(
            "SELECT drawing_key, updated_by_user_id FROM production_drawing_notes ORDER BY drawing_key"))] == [
            ("a", None), ("b", None)]  # 'a' 는 더 늦게 저장한 두 번째 줄만 남았다
        assert {c["name"] for c in inspect(conn).get_columns("production_drawing_notes")} == {
            c.name for c in ProductionDrawingNote.__table__.columns} - {"owner_user_id", "owner_name"}
        assert [u["column_names"] for u in inspect(conn).get_unique_constraints("production_drawing_notes")] == [
            ["order_id", "drawing_key"]]
