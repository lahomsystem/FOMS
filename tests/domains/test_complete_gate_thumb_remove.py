"""시공 완료 준비 창 사진 썸네일 — 크게 보기 · x 뱃지로 지우기(사장님 2026-12-12 핫픽스).

- 썸네일을 누르면 FOMS 공통 확대 창(GlobalImageViewer)으로 연다.
- 썸네일 오른쪽 위 x 뱃지 → DELETE construction/evidence 가 그 장만 뺀다.
- 창을 다시 열면 이미 올린 사진도 썸네일로 다시 그린다.
"""
from __future__ import annotations

from pathlib import Path

from werkzeug.security import generate_password_hash

from db import db_session
from models import Order, OrderAttachment, OrderEvent, User

ROOT = Path(__file__).resolve().parents[2]
THUMBS_JS = (ROOT / "static/js/construction/foms-cgate-thumbs.js").read_text(encoding="utf-8")
GATE_JS = (ROOT / "static/js/construction/foms-complete-gate.js").read_text(encoding="utf-8")
BODY = (ROOT / "templates/construction/partials/dashboard_body.html").read_text(encoding="utf-8")
CSS = (ROOT / "static/css/components/foms-complete-gate.css").read_text(encoding="utf-8")


def _login(client, *, role="ADMIN", team="CONSTRUCTION", suffix="thumb") -> int:
    user = User(username=f"cthumb_{suffix}", password=generate_password_hash("pw"), role=role,
                team=team, name=f"Thumb {suffix}", is_active=True)
    db_session.add(user)
    db_session.commit()
    with client.session_transaction() as sess:
        sess["user_id"] = user.id
        sess["username"] = user.username
        sess["role"] = user.role
    return user.id


def _order() -> int:
    order = Order(received_date="2026-12-12", customer_name="썸네일 고객", phone="010-1111-2222",
                  address="Seoul", product="붙박이장", status="CONSTRUCTION", manager_name="Bob",
                  is_erp_order=True, erp_stage_code="CONSTRUCTION",
                  structured_data={"workflow": {"stage": "CONSTRUCTION"}})
    db_session.add(order)
    db_session.commit()
    return order.id


def _att(order_id: int, name: str) -> int:
    att = OrderAttachment(order_id=order_id, filename=name, file_type="image", category="construction",
                          file_size=10, storage_key=f"orders/{order_id}/{name}")
    db_session.add(att)
    db_session.commit()
    return att.id


def _evidence(order_id: int) -> dict:
    db_session.expire_all()
    order = db_session.get(Order, order_id)
    return ((order.structured_data or {}).get("construction") or {}).get("evidence") or {}


def test_x_뱃지는_그_장만_뺀다(client, app):
    _login(client, suffix="rm")
    oid = _order()
    a1, a2, b1 = _att(oid, "a1.jpg"), _att(oid, "a2.jpg"), _att(oid, "b1.jpg")
    for kind, att in (("after", a1), ("after", a2), ("before", b1)):
        assert client.post(f"/api/orders/{oid}/construction/evidence",
                           json={"kind": kind, "attachment_id": att}).status_code == 200

    resp = client.delete(f"/api/orders/{oid}/construction/evidence", json={"kind": "after", "attachment_id": a1})
    assert resp.status_code == 200, resp.get_data(as_text=True)
    body = resp.get_json()
    assert body["success"] and body["data"]["after"] == [a2] and body["data"]["before"] == [b1]
    ev = _evidence(oid)
    assert ev["after"] == [a2] and ev["before"] == [b1]  # 대조: 다른 장 · 다른 칸은 그대로
    assert db_session.query(OrderEvent).filter_by(order_id=oid, event_type="CONSTRUCTION_EVIDENCE_REMOVED").count() == 1

    # 이미 빠진 장을 또 빼도 200 · 그대로(두 번 눌림)
    again = client.delete(f"/api/orders/{oid}/construction/evidence", json={"kind": "after", "attachment_id": a1})
    assert again.status_code == 200 and _evidence(oid)["after"] == [a2]


def test_x_뱃지_잘못된_값과_권한(client, app):
    _login(client, suffix="bad")
    oid = _order()
    assert client.delete(f"/api/orders/{oid}/construction/evidence",
                         json={"kind": "signature", "attachment_id": 1}).status_code == 400
    assert client.delete(f"/api/orders/{oid}/construction/evidence", json={"kind": "after"}).status_code == 400
    assert client.delete("/api/orders/99999999/construction/evidence",
                         json={"kind": "after", "attachment_id": 1}).status_code == 404


def test_x_뱃지는_시공_권한이_있어야(client, app):
    _login(client, role="STAFF", team=None, suffix="forbid")
    oid = _order()
    resp = client.delete(f"/api/orders/{oid}/construction/evidence", json={"kind": "after", "attachment_id": 1})
    assert resp.status_code == 403


def test_화면_썸네일_누르면_공통_확대_창_x_는_지우기():
    assert "window.GlobalImageViewer.open(files" in THUMBS_JS
    assert "'/construction/evidence'" in THUMBS_JS and "method: 'DELETE'" in THUMBS_JS
    assert "foms-cgate-tile__x" in THUMBS_JS and ".foms-cgate-tile__x {" in CSS
    assert "THUMBS.seed(sheet, orderId, ev)" in GATE_JS  # 다시 열 때 올린 사진을 다시 그린다
    assert "THUMBS.done(imgs[i], att.id)" in GATE_JS  # 다 올라간 뒤에야 x 를 보인다


def test_썸네일_스크립트가_완료_창보다_먼저_실린다():
    i = BODY.index("js/construction/foms-cgate-thumbs.js")
    assert 0 <= i < BODY.index("js/construction/foms-complete-gate.js")
