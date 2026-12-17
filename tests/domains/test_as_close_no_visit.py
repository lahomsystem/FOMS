"""AS 방문 없이 종료 계약 — ``POST /api/orders/<id>/as/close-no-visit``.

접수 · 진행 중인 AS 현재 건을 방문 없이 '완료'로 닫는다. 고정하는 것: 완료일은 오늘 · 건에 ``no_visit``
(사유 · 시각 · 한 사람)를 남긴다 · 방문일은 지우지 않는다 · 완료 메모와 기록 줄에 "방문 없이 종료 — 사유".
대조군: 이미 완료된 AS · AS 없는 주문은 409, 권한 없는 사람은 403, 사유 없음 · 500자 넘김은 400.
이름 · 주소는 지어낸 것.
"""
from __future__ import annotations

import itertools

from werkzeug.security import generate_password_hash

from db import db_session
from foms.services.erp_display import get_today_kst
from foms.services.orders.as_close_no_visit import NO_VISIT_LABEL
from foms.services.orders.as_no_visit_policy import (
    CLOSE_NO_VISIT_FORBIDDEN_MESSAGE,
    NOT_OPEN_MESSAGE,
    as_close_no_visit_allowed,
    as_no_visit_closed,
)
from foms.services.orders.state_axes import read_as_status
from models import Order, User

_seq = itertools.count(1)
REASON = "전화로 해결되어 방문이 필요 없음"
VISIT = "2026-12-20"


def _login(client, *, role: str = "ADMIN", team: str | None = "CS") -> User:
    n = next(_seq)
    user = User(username=f"as-nv-{n}", password=generate_password_hash("pw"), role=role, team=team,
                name=f"가짜사람{n}", is_active=True)
    db_session.add(user)
    db_session.commit()
    with client.session_transaction() as sess:
        sess["user_id"], sess["username"], sess["role"] = user.id, user.username, user.role
    return user


def _order() -> int:
    sd = {"workflow": {"stage": "PRODUCTION"}, "shipment": {"construction_workers": ["가짜기사"]},
          "parties": {"customer": {"name": "가짜고객"}}}
    order = Order(received_date="2026-11-01", customer_name="가짜고객", phone="010-0000-0000", address="가짜시 가짜로 1",
                  product="가짜장", status="PRODUCTION", manager_name="가짜영업", is_erp_order=True,
                  erp_stage_code="PRODUCTION", structured_data=sd)
    db_session.add(order)
    db_session.commit()
    return order.id


def _reload_user(user_id: int) -> User:
    return db_session.get(User, user_id)


def _reload(order_id: int) -> Order:
    db_session.expire_all()
    return db_session.get(Order, order_id)


def _received(client, with_visit: bool = True) -> int:
    oid = _order()
    resp = client.post(f"/api/orders/{oid}/as/register", json={"as_content": "가짜 문짝 처짐"})
    assert resp.status_code == 200, resp.get_data(as_text=True)
    if with_visit:
        resp = client.post(f"/api/orders/{oid}/as/schedule", json={"visit_date": VISIT, "visit_time": "14:30"})
        assert resp.status_code == 200, resp.get_data(as_text=True)
    return oid


def _close(client, oid: int, reason="REASON_DEFAULT"):
    body = {"reason": REASON if reason == "REASON_DEFAULT" else reason}
    return client.post(f"/api/orders/{oid}/as/close-no-visit", json=body)


def _cycle(order: Order) -> dict:
    lifecycle = order.structured_data["as_lifecycle"]
    return next(c for c in lifecycle["cycles"] if c["cycle_id"] == lifecycle["current_cycle_id"])


def _system_lines(order: Order) -> list[str]:
    return [str(e.get("text") or "") for e in ((order.structured_data or {}).get("shipment") or {}).get("as_log") or []
            if e.get("kind") == "system" or e.get("type") == "system"]


# ── 성공 ────────────────────────────────────────────────────────────────────

def test_close_from_received_completes_and_keeps_visit_date(client) -> None:
    user = _login(client)
    user_id = user.id
    oid = _received(client)
    before = _reload(oid)
    cycle_id = before.structured_data["as_lifecycle"]["current_cycle_id"]
    assert before.as_axis_status == "RECEIVED" and as_close_no_visit_allowed(before, user)
    assert not as_no_visit_closed(before)

    resp = _close(client, oid)
    assert resp.status_code == 200, resp.get_data(as_text=True)
    body = resp.get_json()
    assert body == {"success": True, "data": {"order_id": oid, "cycle_id": cycle_id, "status": "AS_COMPLETED"},
                    "error": None}

    saved = _reload(oid)
    cycle = _cycle(saved)
    assert saved.status == "AS_COMPLETED" and read_as_status(saved) == "COMPLETED"
    assert cycle["completed_date"] == get_today_kst().strftime("%Y-%m-%d")
    assert cycle["no_visit"]["by"] == user_id and cycle["no_visit"]["at"]
    assert cycle["no_visit"]["reason"] == REASON
    assert saved.structured_data["schedule"]["as_visit"]["date"] == VISIT   # 방문일은 기록으로 남는다
    assert as_no_visit_closed(saved) and not as_close_no_visit_allowed(saved, _reload_user(user_id))
    assert any(f"{NO_VISIT_LABEL} — {REASON}" in line for line in _system_lines(saved))


def test_reopen_clears_no_visit_mark(client) -> None:
    """완료 취소(재개봉)로 다시 연 건은 방문 없이 종료 표식이 없어야 한다 — 남으면 시공비에서 계속 빠진다."""
    _login(client)
    oid = _received(client)
    assert _close(client, oid).status_code == 200
    assert as_no_visit_closed(_reload(oid))
    resp = client.post(f"/api/orders/{oid}/as/reopen", json={"reason": "잘못 닫음"})
    assert resp.status_code == 200, resp.get_data(as_text=True)
    saved = _reload(oid)
    assert read_as_status(saved) == "RECEIVED"
    assert "no_visit" not in _cycle(saved) and not as_no_visit_closed(saved)


def test_close_from_in_progress(client) -> None:
    _login(client)
    oid = _received(client, with_visit=False)
    assert client.post(f"/api/orders/{oid}/as/start", json={"reason": "가짜 확인", "description": "가짜 처리"}).status_code == 200
    assert _reload(oid).as_axis_status == "IN_PROGRESS"
    assert _close(client, oid).status_code == 200
    saved = _reload(oid)
    assert read_as_status(saved) == "COMPLETED" and as_no_visit_closed(saved)


def test_reason_is_trimmed(client) -> None:
    _login(client)
    oid = _received(client)
    assert _close(client, oid, f"   {REASON}  ").status_code == 200
    assert _cycle(_reload(oid))["no_visit"]["reason"] == REASON


# ── 막는 쪽 ─────────────────────────────────────────────────────────────────

def test_completed_or_missing_as_is_409(client) -> None:
    _login(client)
    oid = _received(client)
    assert _close(client, oid).status_code == 200
    again = _close(client, oid)
    assert again.status_code == 409 and again.get_json()["error"] == NOT_OPEN_MESSAGE
    plain = _order()   # AS 가 없는 주문
    resp = _close(client, plain)
    assert resp.status_code == 409 and resp.get_json()["error"] == NOT_OPEN_MESSAGE
    assert _reload(plain).as_axis_status is None


def test_bad_reason_is_400_and_nothing_changes(client) -> None:
    _login(client)
    oid = _received(client)
    for blank in (None, "", "   "):
        resp = _close(client, oid, blank)
        assert resp.status_code == 400 and resp.get_json()["success"] is False
    assert _close(client, oid, "가" * 501).status_code == 400
    assert _reload(oid).as_axis_status == "RECEIVED"
    assert _close(client, oid, "가" * 500).status_code == 200


def test_permission_is_same_as_cancel(client) -> None:
    _login(client)
    oid = _received(client)
    _login(client, role="STAFF", team="SALES")
    resp = _close(client, oid)
    assert resp.status_code == 403 and resp.get_json()["error"] == CLOSE_NO_VISIT_FORBIDDEN_MESSAGE
    assert _reload(oid).as_axis_status == "RECEIVED"
    _login(client, role="STAFF", team="ACCOUNTING")   # 회계팀은 CS 능력을 같이 갖는다
    assert _close(client, oid).status_code == 200


# ── 템플릿 필터 ─────────────────────────────────────────────────────────────

def test_filters_follow_state_and_user(client) -> None:
    admin_id = _login(client).id
    sales = User(username="as-nv-sales", password="x", role="STAFF", team="SALES", name="가짜영업", is_active=True)
    admin = _reload_user(admin_id)
    plain = _reload(_order())
    assert not as_close_no_visit_allowed(plain, admin) and not as_no_visit_closed(plain)
    assert not as_close_no_visit_allowed(None, admin) and not as_no_visit_closed(None)

    oid = _received(client)
    received = _reload(oid)
    assert as_close_no_visit_allowed(received, admin) and not as_close_no_visit_allowed(received, sales)
    assert not as_close_no_visit_allowed(received, None)

    assert _close(client, oid).status_code == 200
    closed = _reload(oid)
    assert as_no_visit_closed(closed) and not as_close_no_visit_allowed(closed, admin)

    # 그냥 완료한 건은 '방문 없이 종료' 가 아니다.
    other = _received(client)
    assert client.post(f"/api/orders/{other}/as/start", json={"reason": "가짜", "description": "가짜 처리"}).status_code == 200
    assert client.post(f"/api/orders/{other}/as/complete", json={"note": "가짜 완료"}).status_code == 200
    assert not as_no_visit_closed(_reload(other))
