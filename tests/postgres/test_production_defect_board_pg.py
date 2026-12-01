"""PostgreSQL — 생산 불량 모아 보기의 표 ``production_defects``(설계서 2026-12-01 §3-3 · §3-6, 마이그레이션 ``proddefect_01_board``).

* 운영과 같은 PG 에서: 사유 CHECK(넷 밖 거절) · ``event_id`` · ``request_key`` 유일, 주문을 지우면 같이 지워지고 첨부 · 사람을 지우면
  그 칸만 비워진다. 대조군: 같은 주문에 불량 여러 줄은 들어간다.
* 마이그레이션 한 칸 왕복(새 부트스트랩 DB = create_all + stamp head): 내리면 표 · 색인이 사라지고 다른 칸은 그대로, 다시 올리면
  create_all 과 같은 칸 지문(꼴 · NULL · 기본값) · 같은 색인으로 돌아온다. 올릴 때 옛 불량 사건(JSONB 내용)을 옮긴다.

``FOMS_TEST_DATABASE_URL`` 미설정이면 레인을 건너뛴다(conftest). SQLite 쪽은 ``tests/domains/test_production_defect_board_base.py``.
이름은 모두 지어낸 값이다.
"""
from __future__ import annotations

import datetime

import pytest
from alembic import command
from sqlalchemy import create_engine, text
from sqlalchemy.engine.url import URL
from sqlalchemy.exc import IntegrityError

from models import Order, OrderAttachment, ProductionDefect
from tests.postgres.test_migration_chain import _alembic_config, _column_fingerprint, migration_chain_url  # noqa: F401 — fixture

TABLE = "production_defects"
NAMES = {"uq_production_defects_event_id", "uq_production_defects_request_key", "ck_production_defects_reason"}
INDEXES = {"ix_production_defects_reported_at", "ix_production_defects_order_id"}
AT = datetime.datetime(2026, 12, 1, 6, 50)


def _order(session) -> int:
    order = Order(received_date="2026-12-01", customer_name="정하늘", phone="010-0000-0000", address="가짜시", product="가짜장",
                  status="PRODUCTION", is_erp_order=True, erp_stage_code="PRODUCTION",
                  structured_data={"workflow": {"stage": "PRODUCTION"}})
    session.add(order)
    session.flush()
    return int(order.id)


def _defect(order_id: int, **fields) -> ProductionDefect:
    values = dict(order_id=order_id, reason="파손", reported_at=AT, reported_by_name="박엣지", reported_by_label="엣지")
    values.update(fields)
    return ProductionDefect(**values)


def test_reason_check_and_unique_keys(pg_session):
    oid = _order(pg_session)
    pg_session.add_all([_defect(oid, event_id=1, request_key="a" * 32), _defect(oid, reason="기타")])  # 대조군: 한 주문 여러 줄
    pg_session.flush()
    for bad, name in (({"reason": "엉뚱"}, "ck_production_defects_reason"), ({"event_id": 1}, "uq_production_defects_event_id"),
                      ({"request_key": "a" * 32}, "uq_production_defects_request_key")):
        nested = pg_session.begin_nested()
        pg_session.add(_defect(oid, **bad))
        with pytest.raises(IntegrityError, match=name):
            pg_session.flush()
        nested.rollback()


def test_order_delete_cascades_and_attachment_delete_only_unlinks(pg_session):
    oid = _order(pg_session)
    att = OrderAttachment(order_id=oid, filename="불량.jpg", file_type="image", category="production",
                          storage_key=f"orders/{oid}/production/defect/a.jpg")
    pg_session.add(att)
    pg_session.flush()
    pg_session.add(_defect(oid, attachment_id=att.id))
    pg_session.flush()
    pg_session.execute(text("DELETE FROM order_attachments WHERE id = :a"), {"a": att.id})
    row = pg_session.execute(text(f"SELECT attachment_id, reported_by_name FROM {TABLE} WHERE order_id = :o"), {"o": oid}).one()
    assert tuple(row) == (None, "박엣지")
    pg_session.execute(text("DELETE FROM orders WHERE id = :o"), {"o": oid})
    assert pg_session.execute(text(f"SELECT COUNT(*) FROM {TABLE} WHERE order_id = :o"), {"o": oid}).scalar_one() == 0


def test_fk_delete_rules(pg_session):
    """주문 = CASCADE, 첨부 · 알린 사람 · 처리한 사람 = SET NULL(사람이 지워져도 이름 스냅샷은 남는다 — 계정 지우기는 다른 표가 먼저 막는다)."""
    rules = dict(pg_session.execute(text(
        "SELECT a.attname, c.confdeltype FROM pg_constraint c JOIN pg_attribute a ON a.attrelid = c.conrelid AND a.attnum = ANY(c.conkey) "
        f"WHERE c.conrelid = '{TABLE}'::regclass AND c.contype = 'f'")).all())
    assert rules == {"order_id": "c", "attachment_id": "n", "reported_by_user_id": "n", "resolved_by_user_id": "n"}


def test_reported_at_range_uses_its_index(pg_session):
    oid = _order(pg_session)
    pg_session.add_all([_defect(oid, reported_at=AT - datetime.timedelta(hours=i)) for i in range(50)])
    pg_session.flush()
    pg_session.execute(text("SET LOCAL enable_seqscan = off"))  # 줄이 적어도 색인으로 갈 수 있는지(색인이 있는지)만 본다
    plan = "\n".join(r[0] for r in pg_session.execute(text(
        f"EXPLAIN SELECT id FROM {TABLE} WHERE reported_at >= :s ORDER BY reported_at DESC LIMIT 301"), {"s": AT}))
    assert "ix_production_defects_reported_at" in plan and "Seq Scan" not in plan, plan


def test_proddefect_01_round_trip_and_backfill(migration_chain_url: URL, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    import app  # noqa: F401  (모든 모델 모듈을 Base.metadata 에 등록)
    from db import Base

    engine = create_engine(migration_chain_url, connect_args={"client_encoding": "utf8"})

    def tables(conn) -> set[str]:
        return {r[0] for r in conn.execute(text("SELECT tablename FROM pg_tables WHERE schemaname = 'public'"))}

    def names(conn) -> set[str]:
        found = {r[0] for r in conn.execute(text("SELECT conname FROM pg_constraint WHERE conname LIKE '%production_defects%'"))}
        return found | {r[0] for r in conn.execute(text(f"SELECT indexname FROM pg_indexes WHERE tablename = '{TABLE}'"))}

    try:
        Base.metadata.create_all(bind=engine)
        monkeypatch.setenv("DATABASE_URL", migration_chain_url.render_as_string(hide_password=False))
        config = _alembic_config()
        command.stamp(config, "head")
        before = _column_fingerprint(engine)
        with engine.connect() as conn:
            assert TABLE in tables(conn) and NAMES | INDEXES <= names(conn)

        command.downgrade(config, "prodpen_01_pen_record")
        during = _column_fingerprint(engine)
        with engine.begin() as conn:
            assert TABLE not in tables(conn)
            assert set(before) - set(during) == {k for k in before if k[0] == TABLE}  # 다른 칸은 그대로
            meta = Base.metadata.tables  # Core insert = 칸 기본값(파이썬 쪽)을 채운다
            oid = conn.execute(meta["orders"].insert().values(
                received_date="2026-12-01", customer_name="정하늘", phone="010-0000-0000", address="가짜시", product="가짜장",
                status="PRODUCTION").returning(meta["orders"].c.id)).scalar_one()
            conn.execute(meta["order_events"].insert().values(  # 내용 = JSONB(운영과 같은 꼴 — 옮기기가 dict 로 받는다)
                order_id=oid, event_type="PRODUCTION_DEFECT_REPORTED", created_at=AT,
                payload={"reason": "가공 오류", "domain": "PRODUCTION_DOMAIN"}))

        command.upgrade(config, "head")
        assert _column_fingerprint(engine) == before  # create_all 과 같은 꼴 · NULL · 기본값
        with engine.connect() as conn:
            assert NAMES | INDEXES <= names(conn)
            got = conn.execute(text(f"SELECT reason, customer_name, reported_at FROM {TABLE} WHERE order_id = :o"), {"o": oid}).one()
            assert tuple(got) == ("가공 오류", "정하늘", AT)  # JSONB 내용에서 사유를 옮겼다
    finally:
        engine.dispose()
