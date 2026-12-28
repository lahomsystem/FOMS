"""주문 목록 상태 쓰기로 물류 값(실측완료 · 지방실측 · 설치예정 · 상차예정)을 넣어도 단계 칸은 그대로 (2026-12-01 사장님 답 102 '셋 다 고치기').

고치기 전: ERP 주문 대시보드 일괄 '상태 ›'(`/api/bulk_update_order_status`) · 수도권 단건 드롭다운(`/api/update_order_status`)이
legacy 길(`_sync_erp_stage`)에서 `workflow.stage` · `erp_stage_code` 를 그 값으로 덮었다. 이 값들은 단계가 아니라 물류 축 값이라
(`state_axes.LEGACY_STATUS_ALIAS`) 덮인 주문이 생산 화면 · 도면 작업실 · 단계 칩에서 빠지고 출고 화면에만 남았다(출고 1 ↔ 생산 0).
칸 고치기 길(`update_order_field`)은 이미 지켰다.

고친 뒤: 세 쓰기 길이 같은 집합 하나(`STATUS_WRITE_PRESERVE_WORKFLOW_STAGE`)를 쓰고 단계 칸은 건드리지 않는다. 대조군: 본공정
단계 값은 지금처럼 단계를 옮긴다 · 삭제됨은 범위 밖. 2026-12-21(설계서 board-logistics-transition)부터 물류 값은 정식 전환
(LOGISTICS_STATUS_CHANGED)으로 남고, 본 단계를 다시 쓰면 물류 표시가 먼저 닫힌다.
이름은 지어낸 값이다.
"""

from __future__ import annotations

import datetime

import pytest
from werkzeug.security import generate_password_hash

from db import db_session
from foms.services.datetime_kst import get_today_kst
from foms.services.orders.stage_override import MAIN_PIPELINE_CODES
from foms.services.orders.state_axes import read_state_axes
from foms.services.orders.status_constants import (
    STATUS,
    STATUS_WRITE_PRESERVE_WORKFLOW_STAGE,
    should_sync_workflow_stage_on_status,
)
from foms.services.production_home_read_model import build_production_home
from models import Order, OrderEvent, User

LOGISTICS = ("MEASURED", "REGIONAL_MEASURED", "SCHEDULED", "SHIPPED_PENDING")


def _order(stage: str) -> int:
    build = (get_today_kst() + datetime.timedelta(days=3)).isoformat()
    sd = {
        "workflow": {"stage": stage, "stage_updated_at": "2026-11-10T00:00:00"},
        "parties": {"customer": {"name": "윤가을"}, "manager": {"name": "영업가짜"}},
        "items": [{"product_name": "붙박이장", "spec": "1000"}],
        "schedule": {"measurement": {"date": "2026-11-01", "time": ""},
                     "construction": {"raw": build, "date": build, "time": ""}},
        "meta": {"draft": False, "finalized_at": "2026-11-01T00:00:00"},
    }
    order = Order(received_date="2026-11-01", customer_name="윤가을", phone="010-0000-0000",
                  address="가짜시 2", product="붙박이장", status=stage, is_erp_order=True,
                  erp_stage_code=stage, erp_construction_date=build, structured_data=sd)
    db_session.add(order)
    db_session.commit()
    return order.id


def _user(name: str, *, role: str = "STAFF", team: str = "SALES") -> User:
    user = User(username=f"logi_keep_{name}", password=generate_password_hash("pw"), role=role, team=team,
                name=name, is_active=True)
    db_session.add(user)
    db_session.commit()
    return user


def _login(client, user: User) -> None:
    with client.session_transaction() as sess:
        sess["user_id"], sess["username"], sess["role"] = user.id, user.username, user.role


def _write(client, mode: str, order_id: int, status: str):
    if mode == "single":
        return client.post("/api/update_order_status", json={"order_id": order_id, "status": status})
    return client.post("/api/bulk_update_order_status", json={"order_ids": [order_id], "status": status})


def _saved(order_id: int) -> Order:
    db_session.expire_all()
    return db_session.get(Order, order_id)


def _stage_events(order_id: int, kind: str = "STAGE_CHANGED") -> list[dict]:
    rows = (db_session.query(OrderEvent)
            .filter(OrderEvent.order_id == order_id, OrderEvent.event_type == kind)
            .order_by(OrderEvent.id).all())
    return [dict(row.payload or {}) for row in rows]


def test_preserve_set_is_every_non_main_status_but_deleted():
    """범위: 본공정 단계가 아닌 상태 값 전부(삭제됨 빼고). 칸 고치기 길도 같은 집합을 본다."""
    expected = set(STATUS) - set(MAIN_PIPELINE_CODES) - {"DELETED"}
    assert STATUS_WRITE_PRESERVE_WORKFLOW_STAGE == expected
    assert set(LOGISTICS) <= STATUS_WRITE_PRESERVE_WORKFLOW_STAGE
    for code in STATUS:
        assert should_sync_workflow_stage_on_status(code) is (code not in expected), code


@pytest.mark.parametrize("mode", ["single", "bulk"])
@pytest.mark.parametrize("code", LOGISTICS)
def test_logistics_status_keeps_stage_and_stays_on_production_home(client, mode, code):
    """물류 값 → 상태는 바뀌고 단계 칸은 그대로 · 물류 전환 기록 한 줄 · 생산 화면에 남는다 → 지금 단계를 다시 쓰면 풀린다."""
    reader_id = _user(f"r_{mode}_{code}", team="PRODUCTION").id  # 요청 뒤에는 세션이 닫혀 객체를 못 읽는다
    _login(client, _user(f"w_{mode}_{code}"))
    order_id = _order("PRODUCTION")

    resp = _write(client, mode, order_id, code)
    assert resp.status_code == 200, resp.get_data(as_text=True)
    saved = _saved(order_id)
    assert saved.status == code
    assert saved.structured_data["workflow"]["stage"] == "PRODUCTION", "물류 값이 단계 칸을 덮으면 생산 화면에서 빠진다"
    assert saved.erp_stage_code == "PRODUCTION"
    assert _stage_events(order_id) == [], "물류 값은 단계 사건이 아니라 물류 전환으로 남는다(2026-12-21)"
    events = _stage_events(order_id, "LOGISTICS_STATUS_CHANGED")
    assert len(events) == 1
    assert (events[0]["from"], events[0]["to"]) == ("NONE", code)
    axes = read_state_axes(saved)
    assert (axes.main, axes.logistics) == ("PRODUCTION", code)
    rows, _stats = build_production_home(db_session, db_session.get(User, reader_id))
    assert order_id in {r["id"] for r in rows}

    resp = _write(client, mode, order_id, "PRODUCTION")
    assert resp.status_code == 200, resp.get_data(as_text=True)
    back = _saved(order_id)
    assert (back.status, back.structured_data["workflow"]["stage"], back.erp_stage_code) == ("PRODUCTION",) * 3
    assert read_state_axes(back).logistics == "NONE"


@pytest.mark.parametrize("mode", ["single", "bulk"])
def test_control_main_stage_value_still_moves_stage_on_the_same_path(client, mode):
    """대조군 — 물류 표시가 있는 주문에서도 본공정 단계 값은 단계를 옮긴다(2026-12-21 부터 표시를 먼저 닫고 정식 전환)."""
    _login(client, _user(f"ctl_{mode}"))
    order_id = _order("MEASURE")
    _saved(order_id).status = "SCHEDULED"  # 물류 표시(상태 칸만 — 옛 데이터 꼴)
    db_session.commit()

    resp = _write(client, mode, order_id, "DRAWING")
    assert resp.status_code == 200, resp.get_data(as_text=True)
    moved = _saved(order_id)
    assert (moved.status, moved.structured_data["workflow"]["stage"], moved.erp_stage_code) == ("DRAWING",) * 3
    events = _stage_events(order_id)
    assert (events[-1]["from"], events[-1]["to"]) == ("MEASURE", "DRAWING")
    assert not events[-1].get("stage_write_skipped")
    assert read_state_axes(moved).logistics == "NONE"
    closed = _stage_events(order_id, "LOGISTICS_STATUS_CHANGED")
    assert [(e["from"], e["to"]) for e in closed] == [("SCHEDULED", "NONE")]


def test_field_update_path_keeps_stage_for_logistics_too(client):
    """칸 고치기 길(update_order_field)도 같은 규칙 — 고치기 전부터 지켰다(회귀 방지)."""
    _login(client, _user("field", role="ADMIN", team="CS"))
    order_id = _order("PRODUCTION")
    resp = client.post("/api/update_order_field", json={"order_id": order_id, "field": "status", "value": "SHIPPED_PENDING"})
    assert resp.status_code == 200, resp.get_data(as_text=True)
    saved = _saved(order_id)
    assert (saved.status, saved.structured_data["workflow"]["stage"]) == ("SHIPPED_PENDING", "PRODUCTION")
