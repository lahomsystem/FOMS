"""보드 체크리스트의 물류 값이 정식 전환으로 남고, 본 단계를 바꾸면 물류 표시가 닫힌다(설계서 2026-12-21-board-logistics-transition).

고치기 전: 실측 · 지방 보드가 상태 칸에 '설치예정'을 바로 써서 주문 기록이 안 남았고, 본 단계를 바꾸는 저장이 물류 표시를
남겨 다음 계산에서 '설치예정'이 되살아났다(12-21 #6367 완료 탭 누락). 완료된 주문에 다시 찍는 쓰기는 막는다(사장님 답 ①),
보류 · AS 주문은 예전 방식 그대로 둔다(답 ②). 이름은 지어낸 값이다.
"""

from __future__ import annotations

import copy
from functools import partial

import pytest

from db import db_session
from foms.services.orders.state_axes import read_logistics
from models import Order, OrderEvent
from tests.support.session_login import login_new_user

_login = partial(login_new_user, role="ADMIN", team="CS")


def _order(stage: str, *, status: str | None = None, logistics: str | None = None,
           hold: bool = False) -> int:
    sd: dict = {
        "workflow": {"stage": stage},
        "parties": {"customer": {"name": "한가람", "phone": "010-0000-0000"}, "manager": {"name": "영업가짜"}},
        "site": {"address_full": "가짜시 3", "address_main": "가짜시 3", "address_detail": ""},
        "items": [{"product_name": "붙박이장"}],
        "shipment": {},
        "meta": {"draft": False, "finalized_at": "2026-12-01T00:00:00"},
    }
    if logistics is not None:
        sd["shipment"]["logistics_status"] = logistics
    if hold:
        sd["workflow"]["hold"] = {"active": True}
    order = Order(received_date="2026-12-01", customer_name="한가람", phone="010-0000-0000",
                  address="가짜시 3", product="붙박이장", status=status or stage, is_erp_order=True,
                  is_self_measurement=True, erp_stage_code=stage, structured_data=sd)
    db_session.add(order)
    db_session.commit()
    return int(order.id)


def _saved(order_id: int) -> Order:
    db_session.expire_all()
    return db_session.get(Order, order_id)


def _events(order_id: int, kind: str = "LOGISTICS_STATUS_CHANGED") -> list[dict]:
    rows = (db_session.query(OrderEvent)
            .filter(OrderEvent.order_id == order_id, OrderEvent.event_type == kind)
            .order_by(OrderEvent.id).all())
    return [dict(row.payload or {}) for row in rows]


def _write(client, path: str, order_id: int, status: str):
    if path == "field":
        return client.post("/api/update_order_field",
                           json={"order_id": order_id, "field": "status", "value": status})
    if path == "single":
        return client.post("/api/update_order_status", json={"order_id": order_id, "status": status})
    if path == "bulk":
        return client.post("/api/bulk_update_order_status", json={"order_ids": [order_id], "status": status})
    if path == "override":
        return client.post(f"/api/orders/{order_id}/workflow/stage-override",
                           json={"to_stage": status, "reason": "시험", "confirm": True})
    assert path == "listing"
    return client.post("/bulk_action", data={"action": f"status_{status}", "selected_order": [str(order_id)]})


WRITE_PATHS = ["field", "single", "bulk"]


@pytest.mark.parametrize("path", WRITE_PATHS)
def test_board_check_records_one_logistics_event_and_same_value_twice_keeps_one(client, path):
    """보드 체크(설치예정) → 주문 기록 1건 · 같은 값을 다시 보내도 1건 그대로(출고일 저장마다 쌓이지 않는다)."""
    _login(client, f"blt_check_{path}")
    order_id = _order("PRODUCTION", status="MEASURED", logistics="MEASURED")

    for _ in range(2):
        resp = _write(client, path, order_id, "SCHEDULED")
        assert resp.status_code == 200, resp.get_data(as_text=True)
    saved = _saved(order_id)
    assert saved.status == "SCHEDULED"
    assert read_logistics(saved) == "SCHEDULED"
    assert saved.structured_data["workflow"]["stage"] == "PRODUCTION"
    events = _events(order_id)
    assert len(events) == 1, events
    assert (events[0]["from"], events[0]["to"]) == ("MEASURED", "SCHEDULED")
    assert _events(order_id, "STAGE_CHANGED") == []


@pytest.mark.parametrize("path", WRITE_PATHS)
def test_board_uncheck_moves_back_to_measured(client, path):
    """체크 해제(실측완료)도 물류 값이라 SCHEDULED → MEASURED 전환으로 남는다."""
    _login(client, f"blt_uncheck_{path}")
    order_id = _order("PRODUCTION", status="SCHEDULED", logistics="SCHEDULED")

    resp = _write(client, path, order_id, "MEASURED")
    assert resp.status_code == 200, resp.get_data(as_text=True)
    saved = _saved(order_id)
    assert (saved.status, read_logistics(saved)) == ("MEASURED", "MEASURED")
    events = _events(order_id)
    assert [(e["from"], e["to"]) for e in events] == [("SCHEDULED", "MEASURED")]


@pytest.mark.parametrize("path", WRITE_PATHS + ["override", "listing"])
def test_main_stage_change_closes_logistics_marker(client, path):
    """물류 표시가 있는 주문의 본 단계를 바꾸면 표시가 닫혀 '설치예정'이 되살아나지 않는다."""
    _login(client, f"blt_main_{path}")
    order_id = _order("PRODUCTION", status="SCHEDULED", logistics="SCHEDULED")

    resp = _write(client, path, order_id, "CONSTRUCTION")
    assert resp.status_code in (200, 302), resp.get_data(as_text=True)
    saved = _saved(order_id)
    if path != "listing":  # 옛 주문 목록 일괄 작업은 원래 상태 칸만 쓴다(단계는 안 옮긴다)
        assert saved.structured_data["workflow"]["stage"] == "CONSTRUCTION"
    assert read_logistics(saved) == "NONE"
    assert saved.status == "CONSTRUCTION", "물류 표시가 남으면 다음 계산에서 '설치예정'이 되살아난다"
    assert [(e["from"], e["to"]) for e in _events(order_id)] == [("SCHEDULED", "NONE")]


@pytest.mark.parametrize("path", WRITE_PATHS)
def test_completed_order_rejects_logistics_write(client, path):
    """완료된 주문에 보드가 '설치예정'을 다시 찍으면 서버가 막는다 — 완료 탭에서 또 빠지지 않게(사장님 답 ①)."""
    _login(client, f"blt_done_{path}")
    order_id = _order("COMPLETED", status="COMPLETED", logistics="NONE")

    resp = _write(client, path, order_id, "SCHEDULED")
    assert resp.status_code == 409, resp.get_data(as_text=True)
    body = resp.get_json()
    assert body["success"] is False
    if path == "bulk":
        assert body["blocked_completed"] == [order_id]
        assert "이미 완료된 주문" in body["message"]
    else:
        assert body["code"] == "ORDER_COMPLETED"
        assert "이미 완료된 주문" in body["error"]
    saved = _saved(order_id)
    assert (saved.status, read_logistics(saved)) == ("COMPLETED", "NONE")
    assert _events(order_id) == []


@pytest.mark.parametrize("path", ["field", "single"])
def test_control_held_order_keeps_old_way(client, path):
    """대조군(사장님 답 ②) — 보류 중인 주문은 정식 전환을 타지 않고 예전 방식 그대로다."""
    _login(client, f"blt_hold_{path}")
    order_id = _order("PRODUCTION", status="ON_HOLD", hold=True)

    resp = _write(client, path, order_id, "SCHEDULED")
    assert resp.status_code == 200, resp.get_data(as_text=True)
    assert _events(order_id) == []
    assert _saved(order_id).structured_data["workflow"]["hold"] == {"active": True}


def test_control_as_order_keeps_old_way(client):
    """대조군 — AS 가 걸린 주문도 정식 전환을 타지 않는다(예전 방식)."""
    _login(client, "blt_as")
    order_id = _order("COMPLETED", status="AS_RECEIVED")

    _write(client, "field", order_id, "SCHEDULED")
    assert _events(order_id) == []


def test_old_form_save_cannot_revive_logistics_marker(client):
    """오래 열어 둔 수정 화면이 옛 사본(설치예정)을 되실어 저장해도 물류 표시는 서버 값(닫힘)이 이긴다."""
    _login(client, "blt_put")
    order_id = _order("CONSTRUCTION", logistics="SCHEDULED")
    stale_sd = copy.deepcopy(_saved(order_id).structured_data)

    resp = _write(client, "single", order_id, "CS")
    assert resp.status_code == 200, resp.get_data(as_text=True)
    assert read_logistics(_saved(order_id)) == "NONE"

    stale_sd["workflow"]["stage"] = "CS"
    resp = client.put(f"/api/orders/{order_id}/structured",
                      json={"structured_data": stale_sd, "structured_schema_version": 1})
    assert resp.status_code == 200, resp.get_data(as_text=True)
    saved = _saved(order_id)
    assert saved.structured_data["shipment"].get("logistics_status") == "NONE"
    assert read_logistics(saved) == "NONE"
