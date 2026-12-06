"""지방 주문 도면 자동 보내기 — 판단 · 물음 · 알림 · 표시값 · 라우트 시험(설계서 2026-12-06 §4).

일꾼 A 의 발송 함수(``foms.services.orders.share_bundle_send``)는 가짜 모듈로 바꿔 끼운다 — 여기서는 부르는지만 본다.
"""
from __future__ import annotations

import datetime
import sys
import types

import pytest
from sqlalchemy import event
from werkzeug.security import generate_password_hash

from db import db_session
from foms.services.notifications import push_sender
from foms.services.orders import regional_auto_share as ras
from foms.services.orders import share_bundle_send as bundle_send
from models import SecurityLog, Notification, Order, OrderEvent, SystemSetting, User

T0 = "2026-12-06T10:00:00"


def _history(*actions: str) -> dict:
    return {"drawing_transfer_history": [{"action": a, "transferred_at": f"{T0}+{i}"} for i, a in enumerate(actions)]}


def _mk_order(history=("TRANSFER",), **kwargs) -> Order:
    fields = dict(
        received_date=datetime.date(2026, 12, 6), customer_name="이서연", phone="010-1234-6789",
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
    assert note.title == f"고객에게 다시 보낼까요? · 이서연({order.id})"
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
    assert titles == [f"고객에게 도면을 못 보냈습니다 · 이서연({order.id}) · 휴대폰 번호 없음",
                      f"고객에게 도면을 못 보냈습니다 · 이서연({order.id}) · 보내기 실패"]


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


def test_routes_forbidden_for_non_admin(client):
    order = _mk_order()
    _login(client, "STAFF")
    for tail in ("send", "dismiss"):
        resp = client.post(f"/api/regional-share/{order.id}/{tail}", json={})
        assert resp.status_code == 403 and resp.get_json()["success"] is False


def test_routes_conflict_for_partner_order(client):
    order = _mk_order()
    from foms.services.auth import partner_scope
    order.structured_data = {**order.structured_data, "source": partner_scope.PARTNER_SOURCE_MARKER}
    db_session.commit()
    order_id = order.id
    _login(client, "ADMIN")
    for tail in ("send", "dismiss"):
        assert client.post(f"/api/regional-share/{order_id}/{tail}", json={}).status_code == 409


def test_send_route_calls_bundle_send_as_admin(client, monkeypatch):
    order = _mk_order()
    uid = _login(client, "ADMIN")
    ras.record_ask(db_session, order, "revision", 2, 2)
    calls: list[tuple] = []
    fake = types.ModuleType("foms.services.orders.share_bundle_send")

    def _send(order_id, *, actor_user_id, trigger, session=None):
        assert session is db_session  # 같은 세션 — 닫기가 같은 트랜잭션에 얹혀 있다
        assert not ras.has_open_ask(db_session, order_id)
        calls.append((order_id, actor_user_id, trigger))
        return {"ok": True, "status": "sent", "error": None, "event_id": 7}

    fake.send_bundle_alimtalk = _send
    monkeypatch.setattr(bundle_send, "send_bundle_alimtalk", fake.send_bundle_alimtalk)
    order_id = order.id  # 요청이 감사 한 줄을 커밋하고 세션을 닫아 order 가 떨어진다
    resp = client.post(f"/api/regional-share/{order_id}/send", json={})
    assert resp.status_code == 200 and resp.get_json()["data"]["event_id"] == 7
    assert calls == [(order_id, uid, "admin_ask")]
    audit = db_session.query(SecurityLog).filter_by(action="REGIONAL_SHARE_SEND", target_id=order_id).one()
    assert audit.user_id == uid and audit.detail["asked"] is True


def test_dismiss_route_closes_ask(client, pushed):
    order = _mk_order()
    ras.record_ask(db_session, order, "revision", 2, 2)
    order_id = order.id
    _login(client, "ADMIN")
    resp = client.post(f"/api/regional-share/{order_id}/dismiss", json={})
    assert resp.status_code == 200 and resp.get_json()["data"] == {"closed": True}
    assert ras.has_open_ask(db_session, order_id) is False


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
    import foms.api.files.order_routes as order_routes
    import foms.services.storage as storage_module
    fake = _Storage()
    monkeypatch.setattr(storage_module, "_storage_instance", fake)
    monkeypatch.setattr(order_routes, "ASYNC_ATTACHMENT_THUMBNAIL", False)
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
    js = (root / "static/js/orders/dashboard/erp-dashboard-drawing.js").read_text(encoding="utf-8")
    assert html.count("drawing_transfer_upload") >= 4  # 폼 · 세션 시작 · 완료 · 일괄 시작
    assert "drawing_transfer_upload" in js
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


# ── 결함 (4) 관리자 [보내기] 서버 쪽 중복 막기 ───────────────────────────────
def _fake_send(monkeypatch, result=None):
    calls: list[int] = []
    fake = types.ModuleType("foms.services.orders.share_bundle_send")

    def _send(order_id, *, actor_user_id, trigger, session=None):
        calls.append(order_id)
        return result or {"ok": True, "status": "sent", "error": None, "event_id": 1}

    fake.send_bundle_alimtalk = _send
    monkeypatch.setattr(bundle_send, "send_bundle_alimtalk", fake.send_bundle_alimtalk)
    return calls


def test_send_route_409_when_nothing_to_send(client, monkeypatch):
    calls = _fake_send(monkeypatch)
    order = _mk_order()
    _share_event(order, status="sent")
    _login(client, "ADMIN")
    res = client.post(f"/api/regional-share/{order.id}/send", json={})
    assert res.status_code == 409 and res.get_json()["success"] is False and calls == []


def test_send_route_409_when_in_flight(client, monkeypatch, pushed):
    calls = _fake_send(monkeypatch)
    order = _mk_order()
    ras.record_ask(db_session, order, "revision", 2, 2)
    _share_event(order, status="in_flight")
    order_id = order.id
    _login(client, "ADMIN")
    assert client.post(f"/api/regional-share/{order_id}/send", json={}).status_code == 409
    assert calls == [] and ras.has_open_ask(db_session, order_id)


def test_send_route_retries_failed_and_reports_korean_error(client, monkeypatch):
    calls = _fake_send(monkeypatch, {"ok": False, "status": "failed", "error": "INVALID_PHONE",
                                      "error_label": "휴대폰 번호 없음", "event_id": 3})
    order = _mk_order()
    _share_event(order, status="failed", error="INVALID_PHONE")
    order_id = order.id
    _login(client, "ADMIN")
    res = client.post(f"/api/regional-share/{order_id}/send", json={})
    assert res.status_code == 422 and res.get_json()["error"] == "휴대폰 번호 없음" and calls == [order_id]


def test_send_dismiss_routes_409_when_not_regional(client, monkeypatch):
    calls = _fake_send(monkeypatch)
    order = _mk_order(is_regional=False)
    order_id = order.id
    _login(client, "ADMIN")
    for tail in ("send", "dismiss"):
        assert client.post(f"/api/regional-share/{order_id}/{tail}", json={}).status_code == 409
    assert calls == []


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
def test_dashboard_passes_only_rendered_sections():
    import pathlib
    src = (pathlib.Path(__file__).resolve().parents[2] / "foms/web/measurement/dashboard.py").read_text(encoding="utf-8")
    assert "build_share_status(db, share_orders, current_user)" in src
    assert "build_share_status(db, all_regional_orders" not in src
    assert "(*pending_orders, *shipping_alerts, *scheduled_orders)" in src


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


def test_send_route_keeps_ask_open_when_send_rolls_back(client, monkeypatch, pushed):
    order = _mk_order()
    ras.record_ask(db_session, order, "revision", 2, 2)
    order_id = order.id
    _login(client, "ADMIN")
    fake = types.ModuleType("foms.services.orders.share_bundle_send")

    def _send(order_id, *, actor_user_id, trigger, session=None):
        session.rollback()
        return {"ok": False, "status": "skipped", "error": "duplicate_send", "event_id": None}

    fake.send_bundle_alimtalk = _send
    monkeypatch.setattr(bundle_send, "send_bundle_alimtalk", fake.send_bundle_alimtalk)
    assert client.post(f"/api/regional-share/{order_id}/send", json={}).status_code == 422
    assert ras.has_open_ask(db_session, order_id)


def test_send_route_records_failed_event_on_db_error(client, monkeypatch, pushed):
    from sqlalchemy.exc import OperationalError
    order = _mk_order()
    ras.record_ask(db_session, order, "revision", 2, 2)
    order_id = order.id
    _login(client, "ADMIN")
    fake = types.ModuleType("foms.services.orders.share_bundle_send")

    def _send(order_id, *, actor_user_id, trigger, session=None):
        raise OperationalError("x", {}, Exception("db down"))

    def _record(db, oid, *, trigger, error, **kw):
        recorded.append((oid, trigger, error))

    recorded: list[tuple] = []
    fake.send_bundle_alimtalk = _send
    fake.record_failure_after_rollback = _record
    monkeypatch.setattr(bundle_send, "send_bundle_alimtalk", fake.send_bundle_alimtalk)
    monkeypatch.setattr(bundle_send, "record_failure_after_rollback", fake.record_failure_after_rollback)
    assert client.post(f"/api/regional-share/{order_id}/send", json={}).status_code == 500
    assert recorded == [(order_id, "admin_ask", "send_exception")]
    assert ras.error_label("send_exception") != bundle_send._ERROR_FALLBACK
    assert ras.error_label("snapshot_too_large") != bundle_send._ERROR_FALLBACK
