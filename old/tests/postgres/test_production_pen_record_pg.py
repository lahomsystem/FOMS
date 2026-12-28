"""PostgreSQL — 생산 도면 펜 기록의 표 ``production_drawing_notes`` · 계정 칸 둘(설계서 2026-11-28 §3-1 · §4-1, 마이그레이션
``prodpen_01_pen_record``).

* 운영과 같은 PG 에서: 한 주문 · 한 도면 key · 한 사람에 한 줄(유일 제약 — PRODPEN-02 부터 사람마다), 기록 원본은 JSONB, 주문을 지우면 같이 지워지고 첨부를 지우면
  ``attachment_id`` 만 비워진다. 대조군: 같은 주문의 다른 도면 key 는 들어간다.
* 마이그레이션 한 칸 왕복(새 부트스트랩 DB = create_all + stamp head): 내리면 표 · 칸 둘이 사라지고 다른 칸은 그대로, 다시 올리면
  create_all 과 같은 칸 지문(꼴 · NULL · 기본값)으로 돌아온다.

* ``prodpen_02_per_person``: 옛 줄의 주인 채우기 · 주인 없는 줄 지우기 · 사람별 유일 제약, 되돌리기는 도면마다 가장 늦은 한 줄만 남김.

``FOMS_TEST_DATABASE_URL`` 미설정이면 레인을 건너뛴다(conftest). SQLite 쪽은 ``tests/domains/test_production_pen_record_base.py`` · ``test_production_pen_record_migration.py``.
이름은 모두 지어낸 값이다.
"""
from __future__ import annotations

import pytest
from alembic import command
from sqlalchemy import create_engine, text
from sqlalchemy.engine.url import URL
from sqlalchemy.exc import IntegrityError

from werkzeug.security import generate_password_hash

from models import Order, OrderAttachment, ProductionDrawingNote, User
from tests.postgres.test_migration_chain import _alembic_config, _column_fingerprint, migration_chain_url  # noqa: F401 — fixture

TABLE, UNIQUE = "production_drawing_notes", "uq_production_drawing_notes_order_key_owner"
OLD_UNIQUE = "uq_production_drawing_notes_order_key"
USER_COLUMNS = ("production_pen_write", "production_pen_first")


def _order(session) -> int:
    order = Order(received_date="2026-11-28", customer_name="정하늘", phone="010-0000-0000", address="가짜시", product="가짜장",
                  status="PRODUCTION", is_erp_order=True, erp_stage_code="PRODUCTION",
                  structured_data={"workflow": {"stage": "PRODUCTION"}})
    session.add(order)
    session.flush()
    return int(order.id)


def _user(session, tag: str) -> int:
    user = User(username=f"pen_{tag}", password=generate_password_hash("pw"), role="ADMIN", name=f"펜{tag}", is_active=True)
    session.add(user)
    session.flush()
    return int(user.id)


def _note(order_id: int, owner_id: int, key: str = "orders/1/drawing/a.png", **fields) -> ProductionDrawingNote:
    values = dict(order_id=order_id, drawing_key=key, owner_user_id=owner_id, owner_name="김재단", base_w=1478, base_h=1040,
                  updated_by_name="김재단",
                  objects=[{"type": "text", "x": 10, "y": 20, "text": "깊이 620", "fill": "#000000", "fontSize": 24}])
    values.update(fields)
    return ProductionDrawingNote(**values)


def test_one_note_per_order_drawing_key_and_owner(pg_session):
    oid = _order(pg_session)
    kim, park = _user(pg_session, "kim"), _user(pg_session, "park")
    pg_session.add(_note(oid, kim))
    pg_session.add(_note(oid, kim, key="orders/1/drawing/b.png"))  # 대조군: 같은 사람의 다른 장은 된다
    pg_session.add(_note(oid, park))  # 대조군: 같은 장에 다른 사람은 된다(PRODPEN-02)
    pg_session.flush()
    pg_session.add(_note(oid, kim))
    with pytest.raises(IntegrityError, match=UNIQUE):
        pg_session.flush()


def test_owner_is_required(pg_session):
    oid = _order(pg_session)
    note = _note(oid, _user(pg_session, "kim"))
    note.owner_user_id = None
    pg_session.add(note)
    with pytest.raises(IntegrityError, match="owner_user_id"):
        pg_session.flush()


def test_objects_are_jsonb_and_version_defaults_to_one(pg_session):
    oid = _order(pg_session)
    pg_session.add(_note(oid, _user(pg_session, "kim")))
    pg_session.flush()
    row = pg_session.execute(text(
        f"SELECT jsonb_typeof(objects), objects->0->>'text', version FROM {TABLE} WHERE order_id = :o"), {"o": oid}).one()
    assert tuple(row) == ("array", "깊이 620", 1)


def test_order_delete_cascades_and_attachment_delete_only_unlinks(pg_session):
    oid = _order(pg_session)
    att = OrderAttachment(order_id=oid, filename="도면1_생산기록.png", file_type="image", category="production",
                          storage_key=f"orders/{oid}/production/x.png")
    pg_session.add(att)
    pg_session.flush()
    pg_session.add(_note(oid, _user(pg_session, "kim"), attachment_id=att.id))
    pg_session.flush()
    pg_session.execute(text("DELETE FROM order_attachments WHERE id = :a"), {"a": att.id})
    assert pg_session.execute(text(f"SELECT attachment_id FROM {TABLE} WHERE order_id = :o"), {"o": oid}).scalar_one() is None
    pg_session.execute(text("DELETE FROM orders WHERE id = :o"), {"o": oid})
    assert pg_session.execute(text(f"SELECT COUNT(*) FROM {TABLE} WHERE order_id = :o"), {"o": oid}).scalar_one() == 0


def test_prodpen_01_round_trip(migration_chain_url: URL, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    import app  # noqa: F401  (모든 모델 모듈을 Base.metadata 에 등록)
    from db import Base

    engine = create_engine(migration_chain_url, connect_args={"client_encoding": "utf8"})

    def tables(conn) -> set[str]:
        return {r[0] for r in conn.execute(text("SELECT tablename FROM pg_tables WHERE schemaname = 'public'"))}

    def uniques(conn) -> set[str]:
        return {r[0] for r in conn.execute(text(
            f"SELECT conname FROM pg_constraint WHERE conname IN ('{UNIQUE}', '{OLD_UNIQUE}')"))}

    try:
        Base.metadata.create_all(bind=engine)
        monkeypatch.setenv("DATABASE_URL", migration_chain_url.render_as_string(hide_password=False))
        config = _alembic_config()
        command.stamp(config, "head")
        command.downgrade(config, "prodpen_01_pen_record")  # 뒤 마이그레이션(proddefect_01_board …)은 먼저 내린다 — 이 칸 왕복만 본다
        before = _column_fingerprint(engine)
        with engine.connect() as conn:
            assert TABLE in tables(conn) and uniques(conn) == {OLD_UNIQUE}

        command.downgrade(config, "prodpart_03_basic_parts")
        during = _column_fingerprint(engine)
        with engine.connect() as conn:
            assert TABLE not in tables(conn) and uniques(conn) == set()
        gone = set(before) - set(during)
        assert gone == {k for k in before if k[0] == TABLE} | {("users", c) for c in USER_COLUMNS}  # 다른 칸은 그대로

        command.upgrade(config, "prodpen_01_pen_record")
        assert _column_fingerprint(engine) == before  # create_all 과 같은 꼴 · NULL · 기본값
        with engine.connect() as conn:
            assert uniques(conn) == {OLD_UNIQUE}
            assert conn.execute(text(
                "SELECT data_type FROM information_schema.columns WHERE table_name = :t AND column_name = 'objects'"),
                {"t": TABLE}).scalar_one() == "jsonb"
        command.upgrade(config, "head")  # 같은 DB 를 쓰는 다른 왕복 시험을 위해 머리로 되돌려 둔다
    finally:
        engine.dispose()


def test_save_note_holds_no_row_lock_and_no_connection_while_composing(pg_engine, monkeypatch):
    """설계서 2026-12-19 §6.2 — 합치는 동안 주문 줄 잠금도 DB 연결도 쥐지 않는다(1걸음 뒤 rollback 이 연결을 돌려준다).

    합치기 안에서: ① 다른 연결이 그 주문 줄을 ``FOR UPDATE NOWAIT`` 로 잡을 수 있고 ② 풀에서 빌려 간 연결이 0개.
    끝나면 3걸음이 버전을 올려 저장한다. 되돌리면 실패: 잠금을 쥔 채 합침(NOWAIT 가 LockNotAvailable) · 연결을 쥔 채 합침.
    """
    from types import SimpleNamespace

    from sqlalchemy.orm import sessionmaker
    from sqlalchemy.pool import QueuePool

    from tests.support.production_marks_paths import module

    writer = module("drawing_note_write")
    from models import User

    key = "orders/1/drawing/a.png"
    with sessionmaker(bind=pg_engine)() as seed:
        order_id = _order(seed)
        user = User(username=f"pen_pg_{order_id}", password="x", role="STAFF", team="PRODUCTION", name="김재단", is_active=True)
        seed.add(user)
        order = seed.get(Order, order_id)
        order.structured_data = {"workflow": {"stage": "PRODUCTION"},
                                 "drawing_current_files": [{"key": key, "filename": "a.png", "sheet_id": "s"}]}
        seed.commit()
        user_id = int(user.id)

    class Store:
        storage_type = "local"
        uploaded: list = []

        def read_file_bytes(self, k):
            return b"raw"

        def upload_file(self, f, name, folder="uploads"):
            self.uploaded.append(f"{folder}/{name}")
            return {"success": True, "key": f"{folder}/{name}"}

        def delete_file(self, k):
            return True

    seen: dict = {}
    pool_engine = create_engine(pg_engine.url, connect_args={"client_encoding": "utf8"},
                                poolclass=QueuePool, pool_size=1, max_overflow=0)

    def fake_compose(raw, ink):
        seen["checked_out"] = pool_engine.pool.checkedout()
        with pg_engine.connect() as other:  # 다른 연결이 주문 줄을 바로 잡을 수 있어야 한다
            other.execute(text("SELECT id FROM orders WHERE id = :o FOR UPDATE NOWAIT"), {"o": order_id}).one()
            other.rollback()
        seen["lockable"] = True
        return b"png"

    monkeypatch.setattr(writer, "get_storage", lambda: Store())
    monkeypatch.setattr(writer, "compose_note_png", fake_compose)
    monkeypatch.setattr(writer.pen_record, "can_write", lambda u: True)
    monkeypatch.setattr(writer, "user_can_read_order", lambda u, o: True)
    monkeypatch.setattr(writer, "is_part_thumb_image", lambda e: True)
    session = sessionmaker(bind=pool_engine)()
    job = writer.NoteJob(order_id=order_id, key=key, seen_version=0, objects=[{
        "type": "pen", "points": [1, 2, 3, 4], "stroke": "#e11d1d", "strokeWidth": 5}], base_w=1478, base_h=1035, ink=b"ink")
    try:
        result = writer.save_note(session, SimpleNamespace(id=user_id, name="김재단", username="x"), job)
        session.commit()
        assert seen == {"checked_out": 0, "lockable": True}
        assert result["note"]["version"] == 1
        with sessionmaker(bind=pg_engine)() as check:
            assert check.query(ProductionDrawingNote).filter_by(order_id=order_id).one().version == 1
    finally:
        session.close()
        pool_engine.dispose()
        with pg_engine.begin() as conn:
            conn.execute(text("DELETE FROM security_logs WHERE target_id = :o AND target_type = 'order'"), {"o": order_id})
            conn.execute(text("DELETE FROM order_events WHERE order_id = :o"), {"o": order_id})
            conn.execute(text("DELETE FROM order_attachments WHERE order_id = :o"), {"o": order_id})
            conn.execute(text("DELETE FROM orders WHERE id = :o"), {"o": order_id})
            conn.execute(text("DELETE FROM security_principal_versions WHERE user_id = :u"), {"u": user_id})
            conn.execute(text("DELETE FROM users WHERE id = :u"), {"u": user_id})


def _id(conn, sql: str, **params) -> int:
    return int(conn.execute(text(sql), params).scalar_one())


def _chain_note(conn, order_id: int, key: str, updated_at: str, **cols) -> int:
    """prodpen_01 꼴(주인 칸 없음) 표에 raw SQL 로 한 줄 넣는다 — ``cols`` 로 쓴 사람 · 첨부 칸을 덧붙인다."""
    names = ["order_id", "drawing_key", "objects", "base_w", "base_h", "updated_at", *cols]
    marks = [":order_id", ":drawing_key", "CAST(:objects AS jsonb)", ":base_w", ":base_h", ":updated_at", *(f":{c}" for c in cols)]
    return _id(conn, f"INSERT INTO {TABLE} ({', '.join(names)}) VALUES ({', '.join(marks)}) RETURNING id",
               order_id=order_id, drawing_key=key, objects="[]", base_w=10, base_h=10, updated_at=updated_at, **cols)


def test_prodpen_02_fills_owners_then_downgrade_keeps_latest_per_drawing(
    migration_chain_url: URL, monkeypatch: pytest.MonkeyPatch,  # noqa: F811
) -> None:
    import app  # noqa: F401  (모든 모델 모듈을 Base.metadata 에 등록)
    from db import Base
    from sqlalchemy.orm import Session

    engine = create_engine(migration_chain_url, connect_args={"client_encoding": "utf8"})
    try:
        Base.metadata.create_all(bind=engine)
        monkeypatch.setenv("DATABASE_URL", migration_chain_url.render_as_string(hide_password=False))
        config = _alembic_config()
        command.stamp(config, "head")

        with Session(engine) as seed:  # 최신 꼴일 때 ORM 으로 주문 · 사용자 · 첨부를 심는다(뒤 단계에서 칸이 줄어도 줄은 남는다)
            oid = _order(seed)
            kim, park, lee = _user(seed, "m_kim"), _user(seed, "m_park"), _user(seed, "m_lee")
            atts = []
            for n in range(3):
                att = OrderAttachment(order_id=oid, filename=f"도면{n}_생산기록.png", file_type="image", category="production",
                                      storage_key=f"orders/{oid}/production/m{n}.png")
                seed.add(att)
                seed.flush()
                atts.append(int(att.id))
            seed.commit()

        command.downgrade(config, "prodpen_01_pen_record")
        with engine.begin() as conn:
            # 옛 꼴: 쓴 사람은 updated_by → created_by 순으로 주인이 된다. 주인을 알 수 없는 줄은 지워진다.
            by_updater = _chain_note(conn, oid, "k/a.png", "2026-12-01 10:00", updated_by_user_id=kim, updated_by_name="김재단",
                                     created_by_user_id=park)
            by_creator = _chain_note(conn, oid, "k/b.png", "2026-12-01 10:00", created_by_user_id=park)
            orphan = _chain_note(conn, oid, "k/c.png", "2026-12-01 10:00")
            with pytest.raises(IntegrityError, match=OLD_UNIQUE):
                with conn.begin_nested():
                    _chain_note(conn, oid, "k/a.png", "2026-12-02 10:00", updated_by_user_id=lee)  # 옛 제약: 한 도면에 한 줄

        command.upgrade(config, "prodpen_02_per_person")
        with engine.connect() as conn:
            rows = {r[0]: tuple(r[1:]) for r in conn.execute(text(
                f"SELECT id, owner_user_id, owner_name FROM {TABLE} WHERE order_id = :o"), {"o": oid})}
            assert rows == {by_updater: (kim, "김재단"), by_creator: (park, None)}  # 주인 없는 줄(orphan)은 지워졌다
            assert orphan not in rows
            assert conn.execute(text(
                "SELECT is_nullable FROM information_schema.columns WHERE table_name = :t AND column_name = 'owner_user_id'"),
                {"t": TABLE}).scalar_one() == "NO"
            names = {r[0] for r in conn.execute(text(
                f"SELECT conname FROM pg_constraint WHERE conname IN ('{UNIQUE}', '{OLD_UNIQUE}')"))}
            assert names == {UNIQUE}

        with engine.begin() as conn:  # 같은 장에 다른 사람은 들어가고, 같은 사람은 막힌다
            later = _chain_note_owned(conn, oid, "k/a.png", "2026-12-03 10:00", park, atts[0])
            earlier = _chain_note_owned(conn, oid, "k/a.png", "2026-12-02 10:00", lee, atts[1])
            with pytest.raises(IntegrityError, match=UNIQUE):
                with conn.begin_nested():
                    _chain_note_owned(conn, oid, "k/a.png", "2026-12-04 10:00", park, None)
            conn.execute(text(f"UPDATE {TABLE} SET attachment_id = :a WHERE id = :i"), {"a": atts[2], "i": by_updater})

        command.downgrade(config, "prodpen_01_pen_record")
        with engine.connect() as conn:
            left = {r[0] for r in conn.execute(text(f"SELECT id FROM {TABLE} WHERE order_id = :o AND drawing_key = 'k/a.png'"),
                                               {"o": oid})}
            assert left == {later}  # 가장 늦게 저장한 한 줄만 남는다
            assert {by_creator} <= {r[0] for r in conn.execute(text(f"SELECT id FROM {TABLE} WHERE order_id = :o"), {"o": oid})}
            assert earlier not in left and by_updater not in left
            deleted = {r[0]: r[1] is not None for r in conn.execute(text(
                "SELECT id, deleted_at FROM order_attachments WHERE order_id = :o"), {"o": oid})}
            assert deleted == {atts[0]: False, atts[1]: True, atts[2]: True}  # 지운 줄의 첨부만 지운 표시, 남긴 줄 것은 그대로
            cols = {r[0] for r in conn.execute(text(
                "SELECT column_name FROM information_schema.columns WHERE table_name = :t"), {"t": TABLE})}
            assert not {"owner_user_id", "owner_name"} & cols
            names = {r[0] for r in conn.execute(text(
                f"SELECT conname FROM pg_constraint WHERE conname IN ('{UNIQUE}', '{OLD_UNIQUE}')"))}
            assert names == {OLD_UNIQUE}
        command.upgrade(config, "head")  # 같은 DB 를 쓰는 다른 왕복 시험을 위해 머리로 되돌려 둔다
    finally:
        engine.dispose()


def _chain_note_owned(conn, order_id: int, key: str, updated_at: str, owner_id: int, attachment_id: int | None) -> int:
    """prodpen_02 꼴(주인 칸 있음) 표에 raw SQL 로 한 줄 넣는다."""
    return _id(conn, f"INSERT INTO {TABLE} (order_id, drawing_key, objects, base_w, base_h, updated_at, owner_user_id, attachment_id) "
                     "VALUES (:o, :k, CAST('[]' AS jsonb), 10, 10, :u, :w, :a) RETURNING id",
               o=order_id, k=key, u=updated_at, w=owner_id, a=attachment_id)
