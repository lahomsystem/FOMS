"""잘못 접수한 재시공 취소 → AS 접수(사장님 2026-12-21 "재시공 접수 취소 및 as접수 할 수 있게 알고리즘 변경").

고정하는 것:
- 도면팀이 아직 안 정한 건(접수됨)만 [재시공 취소]가 된다. 정한 뒤 · 없는 건은 409(대조군).
- 취소하면 접수 때 닫은 방문 줄(완료 사진 · 서명)이 되살아나고, 도면방에 취소 글이 간다.
- 취소한 주문은 시공팀 [AS 접수]가 더는 막히지 않는다(재시공이 열려 있으면 409 — 대조군).
- 폰 카드 · 현장 상세에 [재시공 취소 · AS 접수] 단추가 접수됨일 때만 선다.
이름 · 주소는 지어낸 것.
"""
from __future__ import annotations

import itertools

import pytest
from werkzeug.security import generate_password_hash

from db import db_session
from foms.services.orders import remake_state as rs
from models import Order, OrderConstructionAttempt, OrderEvent, User

_seq = itertools.count(1)
_EVIDENCE = {"before": [], "after": [{"attachment_id": 1}, {"attachment_id": 2}], "signature": {"attachment_id": 3}}


@pytest.fixture(autouse=True)
def _remake_on(monkeypatch):
    monkeypatch.setenv(rs.FLAG, "true")


@pytest.fixture
def room(monkeypatch):
    from foms.services.notifications import remake_notice

    sent: list[str] = []
    monkeypatch.setattr(remake_notice, "send_drawing_room_message", lambda db, order, text: sent.append(text))
    return sent


def _login(client, *, role: str = "ADMIN", team: str | None = "CS") -> User:
    n = next(_seq)
    user = User(username=f"rmcancel-{n}", password=generate_password_hash("pw"), role=role, team=team,
                name=f"가짜기사{n}", is_active=True)
    db_session.add(user)
    db_session.commit()
    with client.session_transaction() as sess:
        sess["user_id"], sess["username"], sess["role"] = user.id, user.username, user.role
    return user


def _order() -> int:
    sd = {"workflow": {"stage": "CONSTRUCTION"}, "shipment": {"construction_workers": ["가짜기사"]},
          "parties": {"customer": {"name": "가짜고객"}},
          "construction": {"evidence": dict(_EVIDENCE)},
          "items": [{"product_name": "가짜 붙박이장", "quantity": 1}]}
    order = Order(received_date="2026-12-01", customer_name="가짜고객", phone="010-0000-0000", address="가짜시 가짜로 1",
                  product="가짜장", status="CONSTRUCTION", manager_name="가짜영업", is_erp_order=True,
                  erp_stage_code="CONSTRUCTION", structured_data=sd)
    db_session.add(order)
    db_session.commit()
    db_session.add(OrderConstructionAttempt(order_id=order.id, status="IN_PROGRESS", is_current=True,
                                            evidence={"before": [], "after": []}))
    db_session.commit()
    return order.id


def _reload(oid: int) -> Order:
    db_session.expire_all()
    return db_session.get(Order, oid)


def _register(client, oid: int):
    return client.post(f"/api/orders/{oid}/remake", json={"item_refs": ["idx:0"], "reason": "drawing",
                                                          "note": "좌측 데코 추가 설치"})


def _cancel(client, oid: int, key: str | None = None):
    return client.post(f"/api/orders/{oid}/remake/cancel", json={}, headers={"Idempotency-Key": key} if key else {})


def _current_attempt(oid: int):
    return (db_session.query(OrderConstructionAttempt)
            .filter_by(order_id=oid, is_current=True).one_or_none())


def test_cancel_received_reopens_visit_and_tells_drawing_room(client, room) -> None:
    _login(client)
    oid = _order()
    assert _register(client, oid).status_code == 200
    assert _current_attempt(oid) is None  # 접수가 방문 줄을 닫았다
    assert _reload(oid).structured_data["construction"]["evidence"]["after"] == []

    resp = _cancel(client, oid, key="k-cancel")
    body = resp.get_json()
    assert resp.status_code == 200 and body["success"] is True, resp.get_data(as_text=True)
    assert body["data"]["remake"]["status"] == rs.CANCELLED and body["data"]["remake"]["open"] is False
    assert body["data"]["remake"]["note"] == "좌측 데코 추가 설치"  # 화면이 AS 내용 칸에 미리 넣는다
    order = _reload(oid)
    assert order.remake_status is None and rs.remake_open(order) is False
    attempt = _current_attempt(oid)
    assert attempt is not None and attempt.status == "IN_PROGRESS" and attempt.fail_reason is None
    assert order.structured_data["construction"]["evidence"] == _EVIDENCE  # 완료 사진 · 서명이 돌아왔다
    assert "REMAKE_CANCELLED" in {e.event_type for e in db_session.query(OrderEvent).filter_by(order_id=oid)}
    assert room and "잘못 접수해 취소했습니다" in room[-1] and "가짜고객" in room[-1]

    again = _cancel(client, oid, key="k-cancel")  # 같은 열쇠 다시 보내기 — 쓰기 · 알림 없음
    assert again.status_code in (200, 409)
    assert len(room) == 2  # 접수 1 + 취소 1


def test_cancel_after_drawing_team_decided_is_409(client, room) -> None:
    _login(client)
    oid = _order()
    _register(client, oid)
    assert client.post(f"/api/orders/{oid}/remake/decide", json={"route": "factory"}).status_code == 200
    resp = _cancel(client, oid)
    assert resp.status_code == 409 and resp.get_json()["code"] == "REMAKE_DECIDED"
    assert _reload(oid).remake_status == rs.TO_FACTORY


def test_cancel_without_open_remake_is_409(client) -> None:
    _login(client)
    oid = _order()
    resp = _cancel(client, oid)
    assert resp.status_code == 409 and resp.get_json()["code"] == "REMAKE_NOT_OPEN"


def test_cancel_needs_construction_right(client) -> None:
    _login(client)
    oid = _order()
    _register(client, oid)
    _login(client, role="STAFF", team="PRODUCTION")
    assert _cancel(client, oid).status_code == 403
    assert _reload(oid).remake_status == rs.RECEIVED


def test_construction_as_register_blocked_while_open_then_allowed_after_cancel(client, room) -> None:
    from foms.services.orders.remake_state import remake_block_body

    _login(client)
    oid = _order()
    _register(client, oid)
    assert remake_block_body(_reload(oid), "as") is not None  # 대조군: 열려 있으면 AS 접수가 막힌다
    assert _cancel(client, oid).status_code == 200
    assert remake_block_body(_reload(oid), "as") is None


# ── 화면 ─────────────────────────────────────────────────
CARD = "construction/partials/mobile_site_card.html"
BASE = {"id": 7, "customer": "가나다", "day": "2026-12-18", "drawing_missing": False, "phase": "doing",
        "phase_label": "시공중", "address": "어느 시 어느 길 1", "map_query": "어느 시 어느 길 1", "product": "붙박이장"}
OPEN_RM = {"no": 1, "status": "RECEIVED", "visit_date": "", "items": ["슬라이딩 붙박이장"]}


def _card(app, card: dict, *, can: bool = True) -> str:
    with app.test_request_context():
        mod = app.jinja_env.get_template(CARD).make_module({"flag_remake": True})
        return str(mod.site_card(card, can=can))


def test_card_shows_cancel_to_as_only_while_received(app) -> None:
    html = _card(app, {**BASE, "remake": OPEN_RM})
    assert 'data-remake-cancel="7"' in html and "재시공 취소 · AS 접수" in html
    assert "data-remake-cancel" not in _card(app, {**BASE, "remake": {**OPEN_RM, "status": "TO_FACTORY"}})
    assert "data-remake-cancel" not in _card(app, {**BASE, "remake": None})
    assert "data-remake-cancel" not in _card(app, {**BASE, "remake": OPEN_RM}, can=False)


def test_sheet_loads_cancel_script() -> None:
    from pathlib import Path

    sheet = Path("templates/construction/partials/remake_report_sheet.html").read_text(encoding="utf-8")
    assert "js/construction/foms-remake-cancel.js" in sheet
    js = Path("static/js/construction/foms-remake-cancel.js").read_text(encoding="utf-8")
    assert "/remake/cancel" in js and "openAsAcceptModal" in js


def test_installer_cancel_then_as_register_completes_order_with_photos(client, room) -> None:
    """김희철 집 흐름 그대로 — 기사님이 재시공을 잘못 접수 → 취소 → AS 접수 = 주문 완료 + AS 접수됨, 완료 사진 남음."""
    _login(client, role="STAFF", team="CONSTRUCTION")
    oid = _order()
    assert _register(client, oid).status_code == 200
    blocked = client.post(f"/api/orders/{oid}/as/register", json={"as_content": "데코 추가", "billing_type": "free"})
    assert blocked.status_code == 409  # 대조군: 재시공이 열려 있으면 AS 접수가 막힌다
    assert _cancel(client, oid).status_code == 200
    resp = client.post(f"/api/orders/{oid}/as/register", json={"as_content": "데코 추가", "billing_type": "free"})
    assert resp.status_code == 200 and resp.get_json()["success"] is True, resp.get_data(as_text=True)
    order = _reload(oid)
    from foms.services.orders.state_axes import read_as_status, read_main_stage

    assert read_main_stage(order) == "COMPLETED" and read_as_status(order) == "RECEIVED"
    done = db_session.query(OrderConstructionAttempt).filter_by(order_id=oid, status="COMPLETED").one()
    assert done.is_current is False
    assert order.structured_data["construction"]["evidence"] == _EVIDENCE
