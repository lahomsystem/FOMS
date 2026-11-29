"""주문 목록 상태 쓰기로 '보류'(ON_HOLD)를 넣어도 단계 칸은 그대로 (2026-11-29 사장님 답 '단계 칸만 지키기').

고치기 전: 단건 `/api/update_order_status` · 일괄 `/api/bulk_update_order_status` 가 legacy 길
(`_sync_erp_stage`)에서 `workflow.stage` · `erp_stage_code` 를 'ON_HOLD' 로 덮었다. 그러면 단계 배지에
영어 'ON_HOLD' 가 보이고, 단계 칩 · 도면 작업실 목록에서 빠진다(칸 고치기 길 field_update 는 이미 지켰다).

고친 뒤: AS 세 값처럼 사건(STAGE_CHANGED, stage_write_skipped=True)은 남기고 단계 쓰기만 건너뛴다.
같은 화면 길로 상태를 지금 단계 값으로 다시 쓰면 깨끗이 풀린다. 범위는 '보류' 하나 — 물류 값은 넓히지 않았다.
이름은 지어낸 값이다.
"""

from __future__ import annotations

import pytest
from werkzeug.security import generate_password_hash

from db import db_session
from foms.services.orders.state_axes import legacy_status_projection, read_state_axes
from foms.services.orders.status_constants import (
    AS_OVERLAY_PRESERVE_WORKFLOW_STAGE,
    STATUS_WRITE_PRESERVE_WORKFLOW_STAGE,
)
from models import Order, OrderEvent, User


def _order(stage: str) -> int:
    sd = {
        "workflow": {"stage": stage, "stage_updated_at": "2026-11-10T00:00:00"},
        "parties": {"customer": {"name": "윤봄"}},
        "items": [{"product_name": "붙박이장", "spec": "1000", "construction_date": ""}],
        "schedule": {"measurement": {"date": "2026-11-01", "time": ""},
                     "construction": {"raw": "", "date": "", "time": ""}},
        "quests": [{"stage": "실측", "status": "COMPLETED", "created_at": "2026-11-01T00:00:00"},
                   {"stage": "도면", "status": "OPEN", "created_at": "2026-11-02T00:00:00"}],
        "meta": {"draft": False, "finalized_at": "2026-11-01T00:00:00"},
    }
    order = Order(received_date="2026-11-01", customer_name="윤봄", phone="010-0000-0000",
                  address="가짜시 1", product="붙박이장", status=stage, is_erp_order=True,
                  erp_stage_code=stage, structured_data=sd)
    db_session.add(order)
    db_session.commit()
    return order.id


def _login(client, role: str = "STAFF", team: str = "SALES") -> None:
    user = User(username=f"hold_keep_{role.lower()}", password=generate_password_hash("pw"), role=role,
                team=team, name="박반장", is_active=True)
    db_session.add(user)
    db_session.commit()
    with client.session_transaction() as sess:
        sess["user_id"], sess["username"], sess["role"] = user.id, user.username, user.role


def _write(client, mode: str, order_id: int, status: str):
    if mode == "single":
        return client.post("/api/update_order_status", json={"order_id": order_id, "status": status})
    return client.post("/api/bulk_update_order_status", json={"order_ids": [order_id], "status": status})


def _saved(order_id: int) -> Order:
    db_session.expire_all()
    return db_session.get(Order, order_id)


def _stage_events(order_id: int) -> list[dict]:
    rows = (db_session.query(OrderEvent)
            .filter(OrderEvent.order_id == order_id, OrderEvent.event_type == "STAGE_CHANGED")
            .order_by(OrderEvent.id).all())
    return [dict(row.payload or {}) for row in rows]


def test_preserve_set_is_as_three_plus_hold_only():
    """범위 고정: AS 세 값 + '보류' 하나. 물류 값(실측완료 · 설치예정 등)은 이 길에 넓히지 않았다."""
    assert STATUS_WRITE_PRESERVE_WORKFLOW_STAGE == AS_OVERLAY_PRESERVE_WORKFLOW_STAGE | {"ON_HOLD"}
    assert not ({"MEASURED", "REGIONAL_MEASURED", "SCHEDULED", "SHIPPED_PENDING"}
                & STATUS_WRITE_PRESERVE_WORKFLOW_STAGE)


@pytest.mark.parametrize("mode", ["single", "bulk"])
@pytest.mark.parametrize("stage", ["DRAWING", "PRODUCTION"])
def test_hold_keeps_stage_and_unwinds_cleanly(client, mode, stage):
    """'보류' → 단계 칸 그대로 · 사건 한 줄(stage_write_skipped) → 같은 길로 지금 단계를 쓰면 깨끗이 풀린다."""
    _login(client)
    order_id = _order(stage)

    resp = _write(client, mode, order_id, "ON_HOLD")
    assert resp.status_code == 200, resp.get_data(as_text=True)
    held = _saved(order_id)
    assert held.status == "ON_HOLD"
    assert held.structured_data["workflow"]["stage"] == stage, "보류가 단계 칸을 덮으면 배지에 ON_HOLD · 목록에서 빠진다"
    assert held.erp_stage_code == stage
    events = _stage_events(order_id)
    assert len(events) == 1
    assert events[0]["to"] == "ON_HOLD" and events[0]["from"] == stage
    assert events[0]["stage_write_skipped"] is True
    assert events[0]["bulk"] is (mode == "bulk")
    axes = read_state_axes(held)
    assert (axes.main, axes.hold, legacy_status_projection(axes)) == (stage, "HELD", "ON_HOLD")

    resp = _write(client, mode, order_id, stage)
    assert resp.status_code == 200, resp.get_data(as_text=True)
    back = _saved(order_id)
    assert back.status == stage
    assert back.structured_data["workflow"]["stage"] == stage
    assert back.erp_stage_code == stage
    axes = read_state_axes(back)
    assert (axes.main, axes.hold, legacy_status_projection(axes)) == (stage, "NONE", stage)
    events = _stage_events(order_id)
    assert len(events) == 2 and events[1]["stage_write_skipped"] is False


def test_logistics_value_still_writes_stage_not_widened(client):
    """음성 대조군 — 넓히지 않았음을 박는다(설치예정은 지금처럼 단계 칸을 쓴다). 넓히기로 정하면 이 시험을 바꾼다."""
    _login(client, role="ADMIN", team="CS")
    order_id = _order("DRAWING")
    resp = _write(client, "single", order_id, "SCHEDULED")
    assert resp.status_code == 200, resp.get_data(as_text=True)
    saved = _saved(order_id)
    assert saved.status == "SCHEDULED"
    assert saved.structured_data["workflow"]["stage"] == "SCHEDULED"
    assert _stage_events(order_id)[0]["stage_write_skipped"] is False
