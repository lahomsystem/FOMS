"""PostgreSQL — 생산 자재 표 셋(설계서 2026-12-17 production-materials §3, 마이그레이션 ``prodmat_00_production_materials``).

* 운영과 같은 PG 에서: 쓰는 자재 이름은 공백 · 대소문자를 무시하고 하나만(부분 유일 인덱스), 쓰지 않는 이름은 같아도 된다.
  주문을 지우면 사용 줄 · 자재 없음 표시가 같이 지워진다. 자재를 지워도 사용 줄은 남고 ``material_id`` 만 빈다.
* 마이그레이션 한 칸 왕복(새 부트스트랩 DB = create_all + stamp head): 내리면 표 셋과 인덱스가 사라지고 다른 칸은 그대로,
  다시 올리면 create_all 과 같은 칸 지문(꼴 · NULL · 기본값)으로 돌아오고 씨앗 다섯 줄이 들어간다.

``FOMS_TEST_DATABASE_URL`` 미설정이면 레인을 건너뛴다(conftest). SQLite 쪽은 ``tests/domains/test_production_materials.py``.
이름은 모두 지어낸 값이다.
"""
from __future__ import annotations

import pytest
from alembic import command
from sqlalchemy import create_engine, text
from sqlalchemy.engine.url import URL
from sqlalchemy.exc import IntegrityError

from models import Order, ProductionMaterial, ProductionMaterialNone, ProductionMaterialUse
from tests.postgres.test_migration_chain import _alembic_config, _column_fingerprint, migration_chain_url  # noqa: F401 — fixture

MATERIALS, USES, NONE = "production_materials", "production_material_uses", "production_material_none"
NAME_INDEX = "uq_production_materials_active_name"
PREVIOUS = "notiffacts_01"


def _order(session) -> int:
    order = Order(received_date="2026-12-17", customer_name="정하늘", phone="010-0000-0000", address="가짜시", product="가짜장",
                  status="PRODUCTION", is_erp_order=True, erp_stage_code="PRODUCTION",
                  structured_data={"workflow": {"stage": "PRODUCTION"}})
    session.add(order)
    session.flush()
    return int(order.id)


def _material(name: str, **fields) -> ProductionMaterial:
    values = dict(name=name, category="BOARD", unit="장", sort_order=900)
    values.update(fields)
    return ProductionMaterial(**values)


def test_active_name_is_unique_ignoring_spaces_and_case(pg_session):
    pg_session.add(_material("가짜 합판 9T"))
    pg_session.flush()
    pg_session.add(_material("가짜합판  9t"))
    with pytest.raises(IntegrityError, match=NAME_INDEX):
        pg_session.flush()


def test_inactive_name_can_repeat(pg_session):
    pg_session.add(_material("가짜 합판 12T", active=False))
    pg_session.add(_material("가짜 합판 12T", active=False))  # 대조군: 쓰지 않는 이름은 겹쳐도 된다
    pg_session.add(_material("가짜 합판 12T"))
    pg_session.flush()


def test_order_delete_cascades_and_material_delete_only_unlinks(pg_session):
    oid = _order(pg_session)
    material = _material("가짜 자재 7T")
    pg_session.add(material)
    pg_session.flush()
    pg_session.add(ProductionMaterialUse(
        order_id=oid, drawing_ident="sheet:abc", drawing_key="orders/1/drawing/a.png", material_id=material.id,
        material_name="가짜 자재 7T", category="BOARD", unit="장", qty=2, factory=1))
    pg_session.add(ProductionMaterialNone(order_id=oid, drawing_ident="sheet:def", drawing_key="orders/1/drawing/b.png", factory=2))
    pg_session.flush()
    pg_session.execute(text(f"DELETE FROM {MATERIALS} WHERE id = :m"), {"m": material.id})
    assert pg_session.execute(text(f"SELECT material_id FROM {USES} WHERE order_id = :o"), {"o": oid}).scalar_one() is None
    pg_session.execute(text("DELETE FROM orders WHERE id = :o"), {"o": oid})
    for table in (USES, NONE):
        assert pg_session.execute(text(f"SELECT COUNT(*) FROM {table} WHERE order_id = :o"), {"o": oid}).scalar_one() == 0


def test_prodmat_00_round_trip(migration_chain_url: URL, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    import app  # noqa: F401  (모든 모델 모듈을 Base.metadata 에 등록)
    from db import Base

    engine = create_engine(migration_chain_url, connect_args={"client_encoding": "utf8"})

    def tables(conn) -> set[str]:
        return {r[0] for r in conn.execute(text("SELECT tablename FROM pg_tables WHERE schemaname = 'public'"))}

    def name_indexes(conn) -> set[str]:
        return {r[0] for r in conn.execute(text(f"SELECT indexname FROM pg_indexes WHERE indexname = '{NAME_INDEX}'"))}

    try:
        Base.metadata.create_all(bind=engine)
        monkeypatch.setenv("DATABASE_URL", migration_chain_url.render_as_string(hide_password=False))
        config = _alembic_config()
        command.stamp(config, "head")
        command.downgrade(config, "prodmat_00")  # 뒤 마이그레이션은 먼저 내린다 — 이 칸 왕복만 본다
        before = _column_fingerprint(engine)
        with engine.connect() as conn:
            assert {MATERIALS, USES, NONE} <= tables(conn) and name_indexes(conn) == {NAME_INDEX}

        command.downgrade(config, PREVIOUS)
        during = _column_fingerprint(engine)
        with engine.connect() as conn:
            assert not ({MATERIALS, USES, NONE} & tables(conn)) and name_indexes(conn) == set()
        assert set(before) - set(during) == {k for k in before if k[0] in (MATERIALS, USES, NONE)}  # 다른 칸은 그대로

        command.upgrade(config, "prodmat_00")
        assert _column_fingerprint(engine) == before  # create_all 과 같은 꼴 · NULL · 기본값
        with engine.connect() as conn:
            assert name_indexes(conn) == {NAME_INDEX}
            seeds = conn.execute(text(f"SELECT name, category, pinned, active FROM {MATERIALS} ORDER BY sort_order")).all()
        assert [r[0] for r in seeds] == ["18T MDF", "15T PB", "18T PB", "2.7 MDF", "기타"]  # 올리면 씨앗 다섯 줄이 들어간다
        assert all(r[2] and r[3] for r in seeds) and [r[1] for r in seeds].count("BOARD") == 4
    finally:
        engine.dispose()
