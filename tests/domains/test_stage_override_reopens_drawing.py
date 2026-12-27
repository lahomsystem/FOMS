"""도면 단계로 되돌리면 확정 도면이 '수정 요청됨'으로 열린다(2026-12-22 운영 #6060).

생산까지 간 주문을 관리자가 강제로 도면 단계로 되돌렸는데 도면 상태가 CONFIRMED 그대로라
도면 작업실 기본 목록이 확정 주문으로 보고 빼 버렸다. 이제 도면 단계(또는 그 앞)로 되돌리면
RETURNED + 이력 REQUEST_REVISION 이 남아 도면팀 목록에 '수정 요청'으로 뜬다.
"""
from __future__ import annotations

from functools import partial

from db import db_session
from tests.support.drawing_workbench_paths import _workbench_row_in_queue
from models import Order, OrderEvent
from tests.support.session_login import login_user as _login
from tests.support.users import make_user

_make_user = partial(make_user, team="SALES")


def _create_order(*, stage: str, drawing_status: str) -> int:
    sd = {
        "workflow": {"stage": stage},
        "drawing_status": drawing_status,
        "blueprint": {"customer_confirmed": True},
        "drawing_transfer_history": [{"action": "TRANSFER", "at": "2026-12-21 03:00:00"}],
    }
    order = Order(
        received_date="2026-12-01", customer_name="이지수", phone="010-0000-0000",
        address="용인", product="붙박이장", status=stage, is_erp_order=True,
        structured_data=sd, erp_stage_code=stage,
    )
    db_session.add(order)
    db_session.commit()
    return order.id


def _override(client, order_id: int, to_stage: str):
    return client.post(
        f"/api/orders/{order_id}/workflow/stage-override",
        json={"to_stage": to_stage, "reason": "도면 잘못 올림", "confirm": True},
    )


def _saved_sd(order_id: int) -> dict:
    db_session.expire_all()
    return db_session.get(Order, order_id).structured_data


def _last_payload(order_id: int) -> dict:
    ev = (db_session.query(OrderEvent)
          .filter(OrderEvent.order_id == order_id, OrderEvent.event_type == "STAGE_OVERRIDE")
          .order_by(OrderEvent.id.desc()).first())
    return ev.payload


def test_regress_to_drawing_reopens_confirmed_drawing(client):
    _login(client, _make_user("ovr_drw_admin"))
    order_id = _create_order(stage="CONSTRUCTION", drawing_status="CONFIRMED")

    resp = _override(client, order_id, "DRAWING")
    assert resp.status_code == 200, resp.get_json()

    sd = _saved_sd(order_id)
    assert sd["workflow"]["stage"] == "DRAWING"
    assert sd["drawing_status"] == "RETURNED"
    last = sd["drawing_transfer_history"][-1]
    assert last["action"] == "REQUEST_REVISION"
    assert last["stage_override"] is True
    assert "도면 잘못 올림" in last["note"]
    assert len(sd["drawing_transfer_history"]) == 2  # 옛 이력 보존
    assert sd["blueprint"]["customer_confirmed"] is False
    assert _last_payload(order_id).get("drawing_reopened") is True
    # 도면 작업실 기본 목록에 든다(수정 요청 갈래)
    assert _workbench_row_in_queue(False, False, False, False, True, True, False) is True


def test_regress_to_production_keeps_confirmed_drawing(client):
    """대조군 — 생산으로만 되돌리면 도면은 확정 그대로."""
    _login(client, _make_user("ovr_drw_admin2"))
    order_id = _create_order(stage="CONSTRUCTION", drawing_status="CONFIRMED")

    resp = _override(client, order_id, "PRODUCTION")
    assert resp.status_code == 200, resp.get_json()

    sd = _saved_sd(order_id)
    assert sd["drawing_status"] == "CONFIRMED"
    assert len(sd["drawing_transfer_history"]) == 1
    assert "drawing_reopened" not in _last_payload(order_id)


def test_regress_to_drawing_leaves_transferred_drawing(client):
    """대조군 — 확정 전(전달됨) 도면은 손대지 않는다(이미 도면 목록에 뜬다)."""
    _login(client, _make_user("ovr_drw_admin3"))
    order_id = _create_order(stage="CONFIRM", drawing_status="TRANSFERRED")

    resp = _override(client, order_id, "DRAWING")
    assert resp.status_code == 200, resp.get_json()

    sd = _saved_sd(order_id)
    assert sd["drawing_status"] == "TRANSFERRED"
    assert "drawing_reopened" not in _last_payload(order_id)
