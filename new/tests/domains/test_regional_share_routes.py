"""지방 주문 도면 자동 보내기 — 관리자 [보내기] · [보내지 않음] 라우트 시험(설계서 2026-12-06 §4).

판단 · 물음 · 표시값 시험은 test_regional_auto_share.py(파일 크기 래칫 500줄 때문에 나눴다). 발송 함수는 가짜로 바꿔 끼운다.
"""
from __future__ import annotations

import types

import pytest

from db import db_session
from models import SecurityLog
from foms.services.notifications import push_sender
from tests.domains.test_regional_auto_share import _login, _mk_order, _share_event
from tests.support.share_paths import patch_target
from tests.support.share_paths import regional_auto_share as ras
from tests.support.share_paths import share_bundle_send as bundle_send


@pytest.fixture
def pushed(app, monkeypatch):
    calls: list[int] = []
    monkeypatch.setattr(push_sender, "enqueue_push_for_notification", lambda nid, db=None: calls.append(nid))
    return calls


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
    monkeypatch.setattr(*patch_target("button_send_bundle_alimtalk"), fake.send_bundle_alimtalk)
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


# ── 결함 (4) 관리자 [보내기] 서버 쪽 중복 막기 ───────────────────────────────
def _fake_send(monkeypatch, result=None):
    calls: list[int] = []
    fake = types.ModuleType("foms.services.orders.share_bundle_send")

    def _send(order_id, *, actor_user_id, trigger, session=None):
        calls.append(order_id)
        return result or {"ok": True, "status": "sent", "error": None, "event_id": 1}

    fake.send_bundle_alimtalk = _send
    monkeypatch.setattr(*patch_target("button_send_bundle_alimtalk"), fake.send_bundle_alimtalk)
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
    monkeypatch.setattr(*patch_target("button_send_bundle_alimtalk"), fake.send_bundle_alimtalk)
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
    monkeypatch.setattr(*patch_target("button_send_bundle_alimtalk"), fake.send_bundle_alimtalk)
    monkeypatch.setattr(*patch_target("button_record_failure_after_rollback"), fake.record_failure_after_rollback)
    assert client.post(f"/api/regional-share/{order_id}/send", json={}).status_code == 500
    assert recorded == [(order_id, "admin_ask", "send_exception")]
    assert ras.error_label("send_exception") != bundle_send._ERROR_FALLBACK
    assert ras.error_label("snapshot_too_large") != bundle_send._ERROR_FALLBACK


def test_send_route_409_while_waiting_for_fixed_drawing(client, monkeypatch, pushed):
    calls = _fake_send(monkeypatch)
    order = _mk_order(history=("TRANSFER", "REQUEST_REVISION"))
    ras.record_ask(db_session, order, "append", 1, 2)
    order_id = order.id
    _login(client, "ADMIN")
    res = client.post(f"/api/regional-share/{order_id}/send", json={})
    assert res.status_code == 409 and "고쳐지지 않았습니다" in res.get_json()["error"]
    assert calls == [] and ras.has_open_ask(db_session, order_id)
