"""생산 불량 모아 보기 ①단계 바닥 — 스위치 · 새 표 · 마이그레이션(SQLite 레인) · 알리기 길이 새 표에 한 줄 더 쓰기 · 같은 열쇠 다시 오기.

설계서 ``docs/specs/2026-12-01-production-defect-board_SPEC.md`` §3-3 · §3-4 · §3-6 · §4-2 · §8-1 ①(사장님 답 137 "이대로 만들기").
PG 왕복 · 제약 · CASCADE 는 ``tests/postgres/test_production_defect_board_pg.py``. 이름은 모두 지어낸 값이다(박반장 · 박엣지 · 정관리 · 정하늘).

되돌리면 실패: 스위치 기본이 켜짐 · 알리기가 새 표에 안 씀 · 주문 안 기록 · 사건에 줄 번호가 없음 · 같은 열쇠 두 번째가 500 이거나
줄 · 사건 · 감사가 두 번 · 열쇠 없는 옛 요청이 한 건으로 묶임 · 스위치가 꺼지면 줄을 안 씀 · 옮기기를 두 번 돌리면 줄이 늘어남 ·
지운 주문 · 넷 밖 사유 사건까지 옮김 · 사유 넷이 세 곳(API · 모델 CHECK · 마이그레이션)에서 어긋남.
"""
from __future__ import annotations

import copy
import datetime
import importlib.util
from pathlib import Path

import pytest
from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.operations import Operations
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm.attributes import flag_modified

from db import Base, db_session
from foms.api.production.orders import _PRODUCTION_DEFECT_REASONS
from foms.services.orders.delete_retention import _assert_fk_coverage, _referring_fks
from foms.services.production import defect_board
from models import PRODUCTION_DEFECT_REASON_CHECK_SQL, Order, OrderEvent, ProductionDefect, SecurityLog, User
from tests.support.production_factory_seed import factory_user
from tests.support.production_part_claim_seed import login, make_order, make_user
from tests.support.production_roles import label

ROOT = Path(__file__).resolve().parents[2]
MIGRATION = ROOT / "migrations" / "versions" / "proddefect_01_board.py"
SWITCH = defect_board.SWITCH_ENV


@pytest.fixture(autouse=True)
def _switch_off_by_default(monkeypatch):
    monkeypatch.delenv(SWITCH, raising=False)


def _report(client, order_id: int, reason: str = "파손", key: str | None = None):
    headers = {"Idempotency-Key": key} if key else {}
    return client.post(f"/api/orders/{order_id}/production/defect", json={"reason": reason}, headers=headers)


def _rows(order_id: int) -> list[ProductionDefect]:
    db_session.expire_all()
    return db_session.query(ProductionDefect).filter_by(order_id=order_id).order_by(ProductionDefect.id).all()


def _events(order_id: int) -> list[OrderEvent]:
    return db_session.query(OrderEvent).filter_by(order_id=order_id, event_type="PRODUCTION_DEFECT_REPORTED").all()


def _audits(order_id: int) -> int:
    return db_session.query(SecurityLog).filter(SecurityLog.action == "PRODUCTION_DEFECT_REPORTED",
                                                SecurityLog.target_id == str(order_id)).count()


def _with_items(order_id: int, factory_sheets: dict | None = None) -> None:
    order = db_session.get(Order, order_id)
    sd = copy.deepcopy(order.structured_data)
    sd["items"] = [{"product_name": "붙박이장", "spec_width": "2400", "spec_depth": "600", "spec_height": "2300"}]
    if factory_sheets is not None:
        sd["drawing_factory"] = {"sheets": factory_sheets, "files": {}}
    order.structured_data = sd
    order.customer_name = "정하늘"
    flag_modified(order, "structured_data")
    db_session.commit()


# --------------------------------------------------------------------------- #
# 스위치 · 열쇠 · 역할 글
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("value", [None, "", "off", "false", "0"])
def test_switch_is_off_by_default_and_for_off_words(monkeypatch, value):
    if value is not None:
        monkeypatch.setenv(SWITCH, value)
    assert SWITCH == "FOMS_PRODUCTION_DEFECT_BOARD"
    assert defect_board.board_on() is False


@pytest.mark.parametrize("value", ["on", "true", "1"])
def test_switch_turns_on(monkeypatch, value):
    monkeypatch.setenv(SWITCH, value)
    assert defect_board.board_on() is True


def test_request_key_is_per_person_and_none_without_key():
    one = defect_board.request_key(7, "k-1")
    assert one == defect_board.request_key(7, "k-1") and len(one) == 32
    assert defect_board.request_key(8, "k-1") != one  # 엔진 영수증처럼 사람마다 따로
    assert defect_board.request_key(7, None) is None and defect_board.request_key(7, "") is None


def test_reporter_label_by_role(app):
    admin = make_user("정관리", role="ADMIN")
    lead = make_user("박반장", lead=True)
    edge = make_user("박엣지", part="edge")
    sales = make_user("서하나", team="SALES")
    labels = {p.name: defect_board.reporter_label(db_session.get(User, p.id)) for p in (admin, lead, edge, sales)}
    assert labels == {"정관리": "관리자", "박반장": "반장", "박엣지": label("edge"), "서하나": "영업"}
    assert defect_board.reporter_label(None) == ""


def test_window_is_fourteen_days_answer_138():
    assert defect_board.WINDOW_DAYS == 14 and defect_board.LIST_CAP == 300 and defect_board.DEFECTS_TAB == "defects"


# --------------------------------------------------------------------------- #
# 새 표 · 제약
# --------------------------------------------------------------------------- #
def test_table_matches_spec_and_reasons_agree_in_three_places():
    table = ProductionDefect.__table__
    assert table.name == "production_defects"
    assert {c.name for c in table.columns} == {
        "id", "order_id", "event_id", "request_key", "reason", "memo", "attachment_id", "factory", "customer_name",
        "product_label", "reported_by_user_id", "reported_by_name", "reported_by_label", "reported_at",
        "resolved_by_user_id", "resolved_by_name", "resolved_at", "updated_at"}
    assert [c.name for c in table.columns if not c.nullable] == ["id", "order_id", "reason", "reported_at", "updated_at"]
    assert {i.name for i in table.indexes} == {"ix_production_defects_reported_at", "ix_production_defects_order_id"}
    assert ("production_defects", "order_id", "CASCADE") in _referring_fks()
    _assert_fk_coverage()  # 하드 삭제(삭제 보존)가 이 표를 처리한다
    module = _migration()
    assert tuple(module.REASONS) == tuple(_PRODUCTION_DEFECT_REASONS) == tuple(defect_board.REASON_KEYS)
    assert module.REASON_CHECK == PRODUCTION_DEFECT_REASON_CHECK_SQL


def test_reason_check_and_unique_keys(app):
    order = make_order(1)
    now = datetime.datetime(2026, 12, 1, 1, 0)
    db_session.add(ProductionDefect(order_id=order.id, reason="엉뚱한 사유", reported_at=now))
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()
    db_session.add(ProductionDefect(order_id=order.id, reason="파손", reported_at=now, event_id=11, request_key="a" * 32))
    db_session.commit()
    for dup in ({"event_id": 11}, {"request_key": "a" * 32}):
        db_session.add(ProductionDefect(order_id=order.id, reason="기타", reported_at=now, **dup))
        with pytest.raises(IntegrityError):
            db_session.commit()
        db_session.rollback()


# --------------------------------------------------------------------------- #
# 마이그레이션 proddefect_01_board(SQLite 왕복 · 옛 사건 옮기기 — PG 는 tests/postgres)
# --------------------------------------------------------------------------- #
def _migration():
    spec = importlib.util.spec_from_file_location("proddefect_01_unit", MIGRATION)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_migration_is_the_single_head_on_pen_record():
    module = _migration()
    assert (module.revision, module.down_revision) == ("proddefect_01_board", "prodpen_01_pen_record")
    script = ScriptDirectory.from_config(Config(str(ROOT / "alembic.ini")))
    heads = script.get_heads()  # 뒤에 마이그레이션이 붙어도(2026-12-03 prodlang_01) 머리는 하나 · 이 판은 그 사슬 안(펜 기록 시험과 같은 꼴)
    assert len(heads) == 1
    assert "proddefect_01_board" in {r.revision for r in script.iterate_revisions(heads[0], "base")}
    assert module.TABLE == ProductionDefect.__tablename__


def test_migration_round_trip_and_backfill_on_sqlite():
    module = _migration()
    engine = create_engine("sqlite://")
    with engine.begin() as conn, Operations.context(MigrationContext.configure(conn)):
        for name in ("users", "orders", "order_attachments", "order_events"):
            Base.metadata.tables[name].create(conn)
        tables = Base.metadata.tables  # Core insert = 칸 기본값(파이썬 쪽)을 채운다
        conn.execute(tables["users"].insert().values(id=5, username="u5", password="x", name="박엣지", role="STAFF", is_active=True))
        for oid, name in ((1, "정하늘"), (2, "강가을")):
            conn.execute(tables["orders"].insert().values(id=oid, received_date="2026-12-01", customer_name=name, phone="010-0000-0000",
                                                          address="가짜시", product="붙박이장", status="PRODUCTION"))
        events = [  # (id, 주문, 내용, 사람) — 옮길 것 둘 · 대조군 셋(지운 주문 · 넷 밖 사유 · 다른 사건 종류)
            (101, 1, '{"reason": "파손"}', 5, "PRODUCTION_DEFECT_REPORTED"),
            (102, 2, '{"reason": "기타"}', 999, "PRODUCTION_DEFECT_REPORTED"),  # 사람 표에 없는 사람 = 번호 · 이름 비움
            (103, 77, '{"reason": "파손"}', 5, "PRODUCTION_DEFECT_REPORTED"),  # 주문이 없다(완전히 지움)
            (104, 1, '{"reason": "엉뚱"}', 5, "PRODUCTION_DEFECT_REPORTED"),
            (105, 1, '{"reason": "파손"}', 5, "PRODUCTION_STEP_CHECKED"),
        ]
        for eid, oid, payload, uid, kind in events:
            conn.execute(text("INSERT INTO order_events (id, order_id, event_type, payload, created_by_user_id, created_at) "
                              "VALUES (:e, :o, :k, :p, :u, '2026-11-30 06:50:00')"),
                         {"e": eid, "o": oid, "k": kind, "p": payload, "u": uid})
        module.upgrade()
        cols = {c["name"] for c in inspect(conn).get_columns("production_defects")}
        assert cols == {c.name for c in ProductionDefect.__table__.columns}
        got = conn.execute(text("SELECT event_id, order_id, reason, customer_name, reported_by_user_id, reported_by_name, "
                                "reported_at FROM production_defects ORDER BY event_id")).all()
        assert [tuple(r[:6]) for r in got] == [(101, 1, "파손", "정하늘", 5, "박엣지"), (102, 2, "기타", "강가을", None, None)]
        assert str(got[0][6]).startswith("2026-11-30 06:50:00")
        assert module.backfill(conn) == 0  # 두 번 돌려도 줄 그대로(event_id 유일)
        assert conn.execute(text("SELECT COUNT(*) FROM production_defects")).scalar_one() == 2
        module.downgrade()
        assert "production_defects" not in inspect(conn).get_table_names()
        assert conn.execute(text("SELECT COUNT(*) FROM order_events")).scalar_one() == 5  # 사건은 그대로


# --------------------------------------------------------------------------- #
# 알리기 길 — 새 표 한 줄 · 주문 안 기록 · 사건 · 감사(§3-4)
# --------------------------------------------------------------------------- #
def test_report_writes_one_row_with_snapshot_and_links_event(client):
    lead = factory_user("박반장", factory=2, lead=True)
    order = make_order(2)
    _with_items(order.id)
    login(client, lead)
    resp = _report(client, order.id, "가공 오류")
    assert resp.status_code == 200, resp.get_json()
    data = resp.get_json()["data"]
    [row] = _rows(order.id)
    [event] = _events(order.id)
    assert data["defect_id"] == row.id and data["latest"]["defect_id"] == row.id and data["total"] == 1
    assert (row.reason, row.factory, row.reported_by_label, row.reported_by_name, row.reported_by_user_id) == (
        "가공 오류", 2, "반장", "박반장", lead.id)
    assert (row.customer_name, row.product_label) == ("정하늘", "붙박이장 · W2400 × D600 × H2300")
    assert row.event_id == event.id and event.payload["defect_id"] == row.id and row.request_key is None
    assert row.memo is None and row.attachment_id is None and row.resolved_at is None
    saved = db_session.get(Order, order.id)
    assert saved.structured_data["production"]["defects"][-1]["defect_id"] == row.id
    now_utc = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
    assert abs((row.reported_at - now_utc).total_seconds()) < 60  # UTC naive
    assert _audits(order.id) == 1


def test_admin_report_takes_factory_from_one_factory_order(client):
    admin = make_user("정관리", role="ADMIN")
    order = make_order(2)
    sheets = {f["sheet_id"]: 2 for f in db_session.get(Order, order.id).structured_data["drawing_current_files"]}
    _with_items(order.id, sheets)
    login(client, admin)
    assert _report(client, order.id).status_code == 200
    [row] = _rows(order.id)
    assert (row.factory, row.reported_by_label) == (2, "관리자")


def test_same_idempotency_key_twice_is_one_defect(client):
    """같은 열쇠로 두 번(시간 초과 다시 누름 · 오프라인 줄 세움) = 줄 1 · 사건 1 · 감사 1 · 같은 번호, 두 번째도 200(지금은 500 이었다)."""
    edge = make_user("박엣지", part="edge")
    order = make_order(1)
    login(client, edge)
    first = _report(client, order.id, "파손", key="key-1")
    second = _report(client, order.id, "파손", key="key-1")
    assert first.status_code == 200 and second.status_code == 200, second.get_json()
    one, two = first.get_json()["data"], second.get_json()["data"]
    [row] = _rows(order.id)
    row_id, row_key = row.id, row.request_key
    assert one["defect_id"] == two["defect_id"] == row_id and two["total"] == 1 and two["latest"]["defect_id"] == row_id
    assert len(_events(order.id)) == 1 and _audits(order.id) == 1
    assert db_session.get(Order, order.id).mutation_version == 2  # 한 번만 올랐다
    assert row_key == defect_board.request_key(edge.id, "key-1")
    # 대조군: 새 열쇠는 새 불량
    assert _report(client, order.id, "파손", key="key-2").get_json()["data"]["defect_id"] != row_id
    assert len(_rows(order.id)) == 2


def test_old_requests_without_key_stay_separate(client):
    login(client, make_user("박엣지", part="edge"))
    order = make_order(1)
    assert _report(client, order.id).status_code == 200 and _report(client, order.id).status_code == 200
    assert len(_rows(order.id)) == 2 and len(_events(order.id)) == 2


def test_row_is_written_even_when_switch_is_off(client, monkeypatch):
    """스위치는 화면만 — 새 표 쓰기는 마이그레이션이 올라간 뒤부터 늘 쌓인다(§5-6 · §7)."""
    monkeypatch.setenv(SWITCH, "off")
    login(client, make_user("박반장", lead=True))
    order = make_order(1)
    assert _report(client, order.id, "자재 불량").status_code == 200
    assert [r.reason for r in _rows(order.id)] == ["자재 불량"]


def test_bad_reason_writes_nothing(client):
    login(client, make_user("박반장", lead=True))
    order = make_order(1)
    assert _report(client, order.id, "엉뚱한 사유").status_code == 400
    assert _rows(order.id) == [] and _events(order.id) == []
