"""지방 주문 도면 자동 보내기 — 판단 · 물음 · 알림 · 표시값 시험(설계서 2026-12-06 §4). 관리자 라우트는 test_regional_share_routes.py.

일꾼 A 의 발송 함수(``foms.services.orders.share_bundle_send``)는 가짜 모듈로 바꿔 끼운다 — 여기서는 부르는지만 본다.
"""
from __future__ import annotations

import datetime
import types

import pytest
from sqlalchemy import event
from werkzeug.security import generate_password_hash

from db import db_session
from foms.services.notifications import push_sender
from models import Notification, Order, OrderEvent, SystemSetting, User
from tests.support.share_paths import patch_target
from tests.support.share_paths import regional_auto_share as ras

T0 = "2026-12-06T10:00:00"


def _history(*actions: str) -> dict:
    return {"drawing_transfer_history": [{"action": a, "transferred_at": f"{T0}+{i}"} for i, a in enumerate(actions)]}


def _mk_order(history=("TRANSFER",), **kwargs) -> Order:
    fields = dict(
        received_date=datetime.date(2026, 12, 6), customer_name="홍길동", phone="010-1234-6789",
        address="청주", product="가구", status="ERPORDER", is_erp_order=True, is_regional=True,
        structured_data=_history(*history) if history else {},
    )
    fields.update(kwargs)
    order = Order(**fields)
    db_session.add(order)
    db_session.commit()
    return order


def _switch(on: bool = True) -> None:
    db_session.add(SystemSetting(setting_key=ras.SETTING_KEY, setting_value={"enabled": on}))
    db_session.commit()


def _events(order_id: int, event_type: str) -> list[OrderEvent]:
    db_session.expire_all()
    return db_session.query(OrderEvent).filter_by(order_id=order_id, event_type=event_type).all()


def _share_event(order: Order, status="sent", round_at=f"{T0}+0", kind="bundle", **extra) -> OrderEvent:
    row = OrderEvent(order_id=order.id, event_type="SHARE_ALIMTALK",
                     payload={"kind": kind, "status": status, "round_at": round_at, **extra})
    db_session.add(row)
    db_session.commit()
    return row


@pytest.fixture
def pushed(app, monkeypatch):
    calls: list[int] = []
    monkeypatch.setattr(push_sender, "enqueue_push_for_notification", lambda nid, db=None: calls.append(nid))
    return calls


@pytest.fixture
def enqueued(app, monkeypatch):
    calls: list[dict] = []
    fake = types.ModuleType("foms.services.orders.share_bundle_send")

    def _enqueue(db, order, *, round, transfer_count, trigger, transfer_marker):
        calls.append({"order_id": order.id, "round": round, "transfer_count": transfer_count, "trigger": trigger,
                      "transfer_marker": transfer_marker})
        return True

    fake.enqueue_auto_bundle_send = _enqueue
    monkeypatch.setattr(ras, "enqueue_auto_bundle_send", fake.enqueue_auto_bundle_send)
    monkeypatch.setattr(*patch_target("upload_enqueue_auto_bundle_send"), fake.enqueue_auto_bundle_send)
    return calls


# ── 판정 표 ──────────────────────────────────────────────────────────────
def test_first_transfer_enqueues_auto_send(enqueued, pushed):
    _switch()
    order = _mk_order()
    ras.after_drawing_transfer(db_session, order)
    assert enqueued == [{"order_id": order.id, "round": 1, "transfer_count": 1, "trigger": "drawing_transfer",
                         "transfer_marker": f"{T0}+0"}]
    assert not _events(order.id, "REGIONAL_SHARE_ASK")


@pytest.mark.parametrize("history,reason", [
    (("TRANSFER", "REQUEST_REVISION", "TRANSFER"), "revision"),
    (("TRANSFER", "TRANSFER"), "append"),
])
def test_not_first_asks_admin(enqueued, pushed, history, reason):
    _switch()
    order = _mk_order(history=history)
    ras.after_drawing_transfer(db_session, order)
    assert enqueued == []
    asks = _events(order.id, "REGIONAL_SHARE_ASK")
    assert len(asks) == 1 and asks[0].payload["reason"] == reason
    note = db_session.query(Notification).filter_by(notification_type="REGIONAL_SHARE_ASK").one()
    assert note.target_type == "ROLE" and note.target_role == "ADMIN"
    assert note.title == "지방 도면 확인 — 홍길동"
    assert note.facts == {"kind": "regional_share_ask"}
    assert pushed == [note.id]


@pytest.mark.parametrize("case", ["switch_off", "not_regional", "partner", "already_sent"])
def test_nothing_happens(enqueued, pushed, case):
    if case != "switch_off":
        _switch()
    kwargs = {"is_regional": False} if case == "not_regional" else {}
    order = _mk_order(**kwargs)
    if case == "partner":
        order.structured_data = {**order.structured_data, "source": "PARTNER"}
        from foms.services.auth import partner_scope
        if not partner_scope.is_partner_order(order):
            pytest.skip("협력사 표식 모양이 다르다")
    if case == "already_sent":
        _share_event(order, status="sent")
    ras.after_drawing_transfer(db_session, order)
    assert enqueued == []
    assert not _events(order.id, "REGIONAL_SHARE_ASK") and pushed == []


def test_manual_upload_asks_once_for_many_files(pushed):
    _switch()
    order = _mk_order()
    ras.after_drawing_upload(db_session, order, [1])
    ras.after_drawing_upload(db_session, order, [2, 3])
    asks = _events(order.id, "REGIONAL_SHARE_ASK")
    assert len(asks) == 1 and asks[0].payload["reason"] == "manual_upload"
    assert len(pushed) == 1


def test_manual_upload_ignored_when_off_or_not_regional(pushed):
    order = _mk_order()
    ras.after_drawing_upload(db_session, order, [1])  # 스위치 꺼짐
    _switch()
    ras.after_drawing_upload(db_session, _mk_order(is_regional=False), [1])
    assert db_session.query(OrderEvent).filter_by(event_type="REGIONAL_SHARE_ASK").count() == 0


def test_hook_swallows_errors(app, monkeypatch):
    _switch()
    order = _mk_order()
    fake = types.ModuleType("foms.services.orders.share_bundle_send")

    def _boom(*a, **k):
        raise RuntimeError("boom")

    fake.enqueue_auto_bundle_send = _boom
    monkeypatch.setattr(ras, "enqueue_auto_bundle_send", fake.enqueue_auto_bundle_send)
    ras.after_drawing_transfer(db_session, order)  # 예외가 올라오지 않는다


# ── 열린 물음 ────────────────────────────────────────────────────────────
def test_open_ask_not_duplicated_until_sent_or_closed(pushed):
    order = _mk_order()
    assert ras.record_ask(db_session, order, "revision", 2, 2) is True
    assert ras.record_ask(db_session, order, "manual_upload", 2, 2) is False
    assert len(pushed) == 1
    _share_event(order, status="sent")  # 보냄 성공 → 닫힘
    assert ras.has_open_ask(db_session, order.id) is False
    assert ras.record_ask(db_session, order, "revision", 3, 3) is True
    assert ras.close_ask(db_session, order, None) is True
    assert ras.has_open_ask(db_session, order.id) is False
    assert ras.close_ask(db_session, order, None) is False
    assert ras.record_ask(db_session, order, "append", 3, 4) is True
    assert len(pushed) == 3


def test_send_failed_notice_text(pushed):
    order = _mk_order()
    ras.notify_admin_send_failed(db_session, order, "INVALID_PHONE")
    ras.notify_admin_send_failed(db_session, order, "weird")
    titles = [n.title for n in db_session.query(Notification).order_by(Notification.id)]
    assert titles == ["도면 못 보냄 — 홍길동 · 휴대폰 번호 없음", "도면 못 보냄 — 홍길동 · 보내기 실패"]
    assert all(n.facts == {"kind": "regional_share_failed"} for n in db_session.query(Notification))


# ── 표시값 ───────────────────────────────────────────────────────────────
def _admin() -> User:
    user = User(username="adm", password=generate_password_hash("pw"), role="ADMIN", team="CS",
                name="관리자", is_active=True)
    db_session.add(user)
    db_session.commit()
    return user


def test_build_share_status_shapes(app):
    admin = _admin()
    staff = User(username="stf", password="x", role="STAFF", team="CS", name="직원", is_active=True)
    plain, sent, failed, asked = (_mk_order() for _ in range(4))
    _share_event(sent, auto={"trigger": "drawing_transfer"})
    _share_event(failed, status="failed", error="INVALID_PHONE")
    ras.record_ask(db_session, asked, "revision", 2, 2)
    out = ras.build_share_status(db_session, [plain, sent, failed, asked], admin)
    assert out[plain.id]["state"] is None and out[plain.id]["ask"] is None
    s = out[sent.id]
    assert (s["state"], s["auto"], s["trigger_label"], s["phone_tail"]) == ("sent", True, "도면팀 넘김", "6789")
    assert len(s["sent_at"]) == 11 and s["can_act"] is True and isinstance(s["haud"], bool)
    assert (out[failed.id]["state"], out[failed.id]["error_label"]) == ("failed", "휴대폰 번호 없음")
    ask = out[asked.id]["ask"]
    assert ask["reason_label"] == "고친 도면 나옴" and ask["round"] == 2 and ask["first_sent_at"] is None
    assert ras.build_share_status(db_session, [sent], staff)[sent.id]["can_act"] is False
    direct = _mk_order()
    _share_event(direct)
    assert ras.build_share_status(db_session, [direct], admin)[direct.id]["trigger_label"] == "직접 보냄"


def test_build_share_status_query_count_is_flat(app):
    admin = _admin()
    orders = [_mk_order() for _ in range(50)]
    for order in orders[:25]:
        _share_event(order)
    db_session.refresh(admin)
    orders = db_session.query(Order).all()  # 커밋으로 만료된 칸을 미리 다시 읽어 둔다
    for order in orders:
        order.phone, order.id  # noqa: B018
    engine = db_session.get_bind()
    seen: list[str] = []

    def _listen(_c, _cur, statement, *_a):
        seen.append(statement)

    event.listen(engine, "before_cursor_execute", _listen)
    try:
        ras.build_share_status(db_session, orders, admin)
    finally:
        event.remove(engine, "before_cursor_execute", _listen)
    assert len(seen) <= 1, seen


# ── 라우트 ───────────────────────────────────────────────────────────────
def _login(client, role: str) -> int:
    user = User(username=f"u-{role}", password=generate_password_hash("pw"), role=role, team="CS",
                name=role, is_active=True)
    db_session.add(user)
    db_session.commit()
    with client.session_transaction() as sess:
        sess["user_id"] = user.id
        sess["username"] = user.username
        sess["role"] = role
    return user.id


# ── 결함 (1) 넘기기 창 업로드는 갈고리가 무시한다 ─────────────────────────────
class _Storage:
    storage_type = "local"

    def __init__(self):
        self.uploaded: list[str] = []

    def upload_file(self, file_obj, filename, folder="uploads"):
        key = f"{folder}/t_{len(self.uploaded)}_{filename}"
        self.uploaded.append(key)
        return {"success": True, "key": key, "url": f"/fake/{key}", "filename": filename}

    def get_file_type(self, filename):
        return "image"

    def object_exists(self, key):
        return True


@pytest.fixture
def fake_storage(monkeypatch):
    from tests.support.attachments_paths import upload_routes as order_routes
    import foms.services.storage as storage_module
    fake = _Storage()
    monkeypatch.setattr(storage_module, "_storage_instance", fake)
    monkeypatch.setattr(order_routes, "schedule_order_attachment_thumbnail_generation", lambda *a: None)
    return fake


def _upload(client, order_id, **extra):
    import io
    data = {"file": (io.BytesIO(b"\xff\xd8\xff\xe0 x"), "a.jpg"), "category": "drawing",
            "ack_drawing_final": "1", **extra}
    return client.post(f"/api/orders/{order_id}/attachments", data=data, content_type="multipart/form-data")


def test_transfer_window_form_upload_makes_no_ask(client, fake_storage, pushed):
    _switch()
    order = _mk_order()
    _login(client, "ADMIN")
    assert _upload(client, order.id, drawing_transfer_upload="1").status_code == 200
    assert not _events(order.id, "REGIONAL_SHARE_ASK") and pushed == []
    assert _upload(client, order.id).status_code == 200  # 표지 없는 직접 올림은 묻는다
    assert len(_events(order.id, "REGIONAL_SHARE_ASK")) == 1 and len(pushed) == 1


def test_transfer_window_direct_complete_makes_no_ask(client, fake_storage, pushed):
    _switch()
    order = _mk_order()
    _login(client, "ADMIN")
    key = f"orders/{order.id}/drawing/x_a.jpg"
    body = {"key": key, "filename": "a.jpg", "category": "drawing", "size": 10, "ack_drawing_final": 1}
    res = client.post(f"/api/orders/{order.id}/attachments/complete", json={**body, "drawing_transfer_upload": 1})
    assert res.status_code == 200, res.get_json()
    assert not _events(order.id, "REGIONAL_SHARE_ASK")
    res = client.post(f"/api/orders/{order.id}/attachments/complete", json=body)
    assert res.status_code == 200, res.get_json()
    assert len(_events(order.id, "REGIONAL_SHARE_ASK")) == 1


def test_transfer_upload_marker_is_sent_by_every_transfer_window_request():
    import pathlib
    root = pathlib.Path(__file__).resolve().parents[2]
    html = (root / "templates/drawing/partials/workbench_detail_body.html").read_text(encoding="utf-8")
    assert html.count("drawing_transfer_upload") >= 4  # 폼 · 세션 시작 · 완료 · 일괄 시작
    assert ras.is_transfer_upload("1") and ras.is_transfer_upload(1) and not ras.is_transfer_upload("") \
        and not ras.is_transfer_upload(None) and not ras.is_transfer_upload("0")


# ── 결함 (2) record_ask 는 주문 행을 잠근 뒤 확인한다 ─────────────────────────
def test_record_ask_locks_order_row_before_checking(pushed, monkeypatch):
    order = _mk_order()
    order_of_calls: list[str] = []
    real_lock, real_has = ras.lock_order_row, ras.has_open_ask
    monkeypatch.setattr(ras, "lock_order_row", lambda db, oid: (order_of_calls.append("lock"), real_lock(db, oid))[1])
    monkeypatch.setattr(ras, "has_open_ask", lambda db, oid: (order_of_calls.append("check"), real_has(db, oid))[1])
    assert ras.record_ask(db_session, order, "revision", 2, 2) is True
    assert order_of_calls[:2] == ["lock", "check"]


# ── 결함 (5) 넘기기 취소 → 다시 넘김 ─────────────────────────────────────────
def test_current_transfer_marker_changes_per_transfer():
    order = _mk_order(history=("TRANSFER",))
    first = ras.current_transfer_marker(order)
    order.structured_data = {"drawing_transfer_history": [{"action": "TRANSFER", "transferred_at": "2026-12-06T11:00:00"}]}
    assert first == f"{T0}+0" and ras.current_transfer_marker(order) == "2026-12-06T11:00:00"
    assert ras.current_transfer_marker(_mk_order(history=())) is None


def test_retransfer_after_sent_asks_instead_of_auto_send(enqueued, pushed):
    _switch()
    order = _mk_order()
    _share_event(order, status="sent", round_at="2026-12-06T09:00:00")  # 취소 전 넘김에서 이미 보냄
    ras.after_drawing_transfer(db_session, order)
    assert enqueued == []
    asks = _events(order.id, "REGIONAL_SHARE_ASK")
    assert len(asks) == 1 and asks[0].payload["reason"] == "resend"
    assert ras.build_share_status(db_session, [order], _admin())[order.id]["ask"]["reason_label"] == "다시 넘긴 도면"


# ── 결함 (8) · 가벼운 것 ────────────────────────────────────────────────────
def test_dashboard_passes_only_rendered_sections(client, monkeypatch):
    """보냄 표시를 그리는 진행 중 · 상차 예정 · 설치 예정 주문만 그 차례로 넘긴다. 완료 · AS 주문은 빠진다."""
    made = {status: _mk_order(status=status, **more).id for status, more in (
        ("SCHEDULED", {}), ("COMPLETED", {}), ("AS_RECEIVED", {}), ("AS_COMPLETED", {}), ("MEASURED", {}),
        ("SHIPPED_PENDING", {"measurement_completed": True, "shipping_scheduled_date": "2099-01-02"}))}
    uid = _login(client, "ADMIN")
    seen: list[tuple] = []
    monkeypatch.setattr(*patch_target("dashboard_build_share_status"),
                        lambda db, orders, user: seen.append(([o.id for o in orders], user.id)) or {})
    assert client.get("/regional_dashboard").status_code == 200
    assert seen == [([made["MEASURED"], made["SHIPPED_PENDING"], made["SCHEDULED"]], uid)]


def test_phone_tail_prefers_event_payload(app):
    order = _mk_order()
    _share_event(order, phone_tail="1111")
    out = ras.build_share_status(db_session, [order], _admin())
    assert out[order.id]["phone_tail"] == "1111"


# ── 검토 결함 3 · 1 · 2 ──────────────────────────────────────────────────
def test_hotfix_first_transfer_asks_instead_of_auto_send(enqueued, pushed):
    """생산 단계 '바로 반영' 이 첫 넘기기여도 저절로 보내지 않고 reason hotfix 로 묻는다."""
    _switch()
    order = _mk_order()
    sd = dict(order.structured_data)
    sd["drawing_transfer_history"] = [{"action": "TRANSFER", "transferred_at": f"{T0}+0", "hotfix": True}]
    order.structured_data = sd
    db_session.commit()
    ras.after_drawing_transfer(db_session, order)
    assert enqueued == []
    asks = _events(order.id, "REGIONAL_SHARE_ASK")
    assert len(asks) == 1 and asks[0].payload["reason"] == "hotfix"
    assert ras.REASON_LABELS["hotfix"] == "바로 반영 도면"


def test_close_ask_without_commit_rolls_back_with_transaction(pushed):
    order = _mk_order()
    ras.record_ask(db_session, order, "revision", 2, 2)
    order_id = order.id
    assert ras.close_ask(db_session, order, 1, commit=False) is True
    assert not ras.has_open_ask(db_session, order_id)
    db_session.rollback()
    assert ras.has_open_ask(db_session, order_id)  # 커밋 전이라 되돌리면 물음이 다시 열린다


# ── 수정 요청 대기 · 새 회차 물음 ─────────────────────────────────────────
def test_waiting_for_fixed_drawing_follows_history(app):
    assert ras.waiting_for_fixed_drawing(_mk_order(history=("TRANSFER", "REQUEST_REVISION"))) is True
    assert ras.waiting_for_fixed_drawing(_mk_order(history=("REQUEST_REVISION",))) is True
    assert ras.waiting_for_fixed_drawing(_mk_order(history=("TRANSFER", "REQUEST_REVISION", "TRANSFER"))) is False
    assert ras.waiting_for_fixed_drawing(_mk_order(history=("TRANSFER", "REVISION_CANCELLED"))) is False
    assert ras.waiting_for_fixed_drawing(_mk_order(history=None)) is False
    assert ras.waiting_for_fixed_drawing(_mk_order(structured_data={"drawing_transfer_history": "x"})) is False


def test_record_ask_supersedes_older_round(pushed):
    order = _mk_order()
    assert ras.record_ask(db_session, order, "append", 1, 2) is True
    assert ras.record_ask(db_session, order, "append", 1, 3) is False
    assert len(pushed) == 1
    assert ras.record_ask(db_session, order, "revision", 2, 3) is True
    assert len(pushed) == 2
    closed = _events(order.id, ras.EVENT_ASK_CLOSED)
    assert len(closed) == 1 and closed[0].payload == {"superseded": True}
    assert ras.has_open_ask(db_session, order.id) is True
