"""PostgreSQL — 생산 불량 모아 보기의 표 ``production_defects``(설계서 2026-12-01 §3-3 · §3-6, 마이그레이션 ``proddefect_01_board``).

* 운영과 같은 PG 에서: 사유 CHECK(넷 밖 거절) · ``event_id`` · ``request_key`` 유일, 주문을 지우면 같이 지워지고 첨부 · 사람을 지우면
  그 칸만 비워진다. 대조군: 같은 주문에 불량 여러 줄은 들어간다.
* 마이그레이션 한 칸 왕복(새 부트스트랩 DB = create_all + stamp head): 내리면 표 · 색인이 사라지고 다른 칸은 그대로, 다시 올리면
  create_all 과 같은 칸 지문(꼴 · NULL · 기본값) · 같은 색인으로 돌아온다. 올릴 때 옛 불량 사건(JSONB 내용)을 옮긴다.
* ②단계 [처리했어요] 두 사람 동시(§8-1 ② "두 세션 동시 처리 = 한 사람만 적힘"): 연결 B 가 그 줄을 ``FOR UPDATE`` 로 쥐고 정관리
  처리를 쓴 뒤 커밋 전에 기다리는 동안 진짜 라우트(스레드 A — 박반장)를 부른다. A 는 잠금에서 기다렸다가 B 가 쓴 값을 읽어 200 + 정관리
  (사건 · 감사 0). 음성 대조(``mode="plain"``): 라우트 조회를 잠금 없는 조회로 되돌리면 A 가 옛 값(처리 전)을 읽어 박반장으로 덮어쓴다.

``FOMS_TEST_DATABASE_URL`` 미설정이면 레인을 건너뛴다(conftest). SQLite 쪽은 ``tests/domains/test_production_defect_board_base.py``.
이름은 모두 지어낸 값이다.
"""
from __future__ import annotations

import datetime
import threading
import time

import pytest
from alembic import command
from sqlalchemy import create_engine, text
from sqlalchemy.engine.url import URL
from sqlalchemy.exc import IntegrityError

from models import Order, OrderAttachment, OrderEvent, ProductionDefect, SecurityLog, User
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
            # 다른 칸은 그대로 — 뒤 마이그레이션(prodlang_01 의 계정 언어 칸 · instpay_00 의 설치 시공비 표 셋 ·
            # csagent_09 의 사례 지식 칸 · aistaff_01 의 채점 까닭 칸 셋 · remake_00 의 재시공 상태 칸 · asinst_01 의 AS 담당 칸 · askind_01 의 AS 첨부 종류 칸 · dayoff_01 의 휴무 신청 표 · notiffacts_01 의 알림 사실 칸 · prodmat_00 의 자재 표 셋 · notifoff_01 의 끈 알림 칸 · prodpen_02 의 펜 기록 주인 칸 둘 · menuchoice_01 의 보이는 메뉴 칸)은 같이 내려갔다가 아래 head 올림에서 돌아온다
            later = ({k for k in before if k[0].startswith("installer_pay_") or k[0] == "installer_dayoff_requests" or k[0].startswith("production_material")}
                     | {("users", "production_lang"), ("cs_agent_turns", "knowledge_link"), ("orders", "remake_status"), ("users", "as_installer"),
                        ("order_attachments", "as_kind"), ("notifications", "facts"),
                        ("users", "notification_off"), ("production_drawing_notes", "owner_user_id"),
                        ("production_drawing_notes", "owner_name"), ("users", "menu_choice")}
                     | {("ai_staff_eval_marks", c) for c in ("judge_why", "judge_votes", "tries")})
            assert set(before) - set(during) == {k for k in before if k[0] == TABLE} | later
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


# --------------------------------------------------------------------------- #
# ②단계 — [처리했어요] 두 사람 동시
# --------------------------------------------------------------------------- #
_HOLD_SECONDS = 1.0


@pytest.fixture
def pg_app(pg_engine, monkeypatch):
    """전역 db_session 을 PG 엔진에 묶은 Flask 앱(끝에 원래 엔진으로 되돌린다) · '불량' 탭 스위치 켬."""
    import foms.platform.http as platform_http
    from app import app as flask_app
    from db import db_session, engine as default_engine
    from foms.services.production.defect_board import SWITCH_ENV

    monkeypatch.setenv(SWITCH_ENV, "on")
    db_session.remove()
    db_session.configure(bind=pg_engine)
    flask_app.config["TESTING"] = True
    monkeypatch.setattr(platform_http, "touch_last_seen", lambda user: False)
    try:
        yield flask_app
    finally:
        db_session.remove()
        db_session.configure(bind=default_engine)


def _seed_race(pg_engine) -> tuple[int, int, tuple[int, str, str], int]:
    """(주문, 불량 줄, 박반장(id, username, role), 정관리 id) — 커밋한다."""
    from sqlalchemy.orm import sessionmaker
    from werkzeug.security import generate_password_hash

    tag = f"{int(time.time() * 1000) % 1000000}"
    s = sessionmaker(bind=pg_engine)()
    try:
        lead = User(username=f"dr_l_{tag}", password=generate_password_hash("pw"), role="STAFF", team="PRODUCTION", name="박반장",
                    is_active=True, production_lead=True)
        admin = User(username=f"dr_a_{tag}", password=generate_password_hash("pw"), role="ADMIN", name="정관리", is_active=True)
        s.add_all([lead, admin])
        s.flush()
        oid = _order(s)
        row = _defect(oid)
        s.add(row)
        s.commit()
        return oid, int(row.id), (lead.id, lead.username, lead.role), admin.id
    finally:
        s.close()


def _hold_and_resolve(pg_engine, defect_id: int, admin_id: int, started, done) -> None:
    """연결 B: 그 줄을 FOR UPDATE 로 쥐고 정관리 처리를 쓴 뒤 커밋 전 대기 → 커밋."""
    from sqlalchemy.orm import sessionmaker

    s = sessionmaker(bind=pg_engine)()
    try:
        row = s.query(ProductionDefect).filter(ProductionDefect.id == defect_id).with_for_update().one()
        row.resolved_by_user_id, row.resolved_by_name, row.resolved_at = admin_id, "정관리", AT
        s.flush()
        started.set()
        time.sleep(_HOLD_SECONDS)
        s.commit()
    finally:
        s.close()
        done.set()


def _plain_line(db, order_id, defect_id):
    """음성 대조용: 잠그지 않는 조회."""
    return (db.query(ProductionDefect, Order).join(Order, Order.id == ProductionDefect.order_id)
            .filter(ProductionDefect.id == defect_id, ProductionDefect.order_id == order_id).one_or_none())


@pytest.mark.parametrize("mode", ["lock", "plain"])
def test_two_people_resolving_at_once_write_one_name(pg_engine, pg_app, monkeypatch, mode):
    import foms.api.production.defects as defects_api
    from sqlalchemy.orm import sessionmaker

    oid, did, lead, admin_id = _seed_race(pg_engine)
    if mode == "plain":
        monkeypatch.setattr(defects_api, "_locked_line", _plain_line)
    started, done = threading.Event(), threading.Event()
    tb = threading.Thread(target=_hold_and_resolve, args=(pg_engine, did, admin_id, started, done))
    tb.start()
    assert started.wait(5.0), "연결 B 가 잠금을 잡지 못했다"
    out: dict = {}

    def _call():
        client = pg_app.test_client()
        with client.session_transaction() as sess:
            sess["user_id"], sess["username"], sess["role"] = lead
        t0 = time.monotonic()
        resp = client.post(f"/api/orders/{oid}/production/defects/{did}/resolve", json={"done": True})
        out["elapsed"], out["status"], out["json"] = time.monotonic() - t0, resp.status_code, resp.get_json()

    ta = threading.Thread(target=_call)
    ta.start()
    ta.join(15.0)
    tb.join(15.0)
    assert "status" in out, "라우트 A 가 끝나지 않았다"
    s = sessionmaker(bind=pg_engine)()
    try:
        name = s.query(ProductionDefect.resolved_by_name).filter(ProductionDefect.id == did).scalar()
        events = s.query(OrderEvent).filter(OrderEvent.order_id == oid, OrderEvent.event_type == "PRODUCTION_DEFECT_RESOLVED").count()
        audits = s.query(SecurityLog).filter(SecurityLog.action == "PRODUCTION_DEFECT_RESOLVED",
                                             SecurityLog.target_id == str(oid)).count()
    finally:
        s.close()
    if mode == "plain":  # 음성 대조: 잠그지 않으면 옛 값(처리 전)을 읽고 B 를 덮어쓴다
        assert out["status"] == 200 and name == "박반장" and events == 1, (out, name, events)
        return
    assert out["elapsed"] >= _HOLD_SECONDS * 0.5, out  # 잠금에서 기다렸다
    assert out["status"] == 200 and out["json"]["data"]["defect"]["by"] == "정관리", out
    assert name == "정관리" and events == 0 and audits == 0
