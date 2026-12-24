"""재시공이 열린 주문은 완료로 넘어가지 않는다 — CS · 지방 완료 · 상태 변경 · 강제 단계 변경 · 밤 자동 완료(잠근 뒤).

설계서 docs/specs/2026-12-16-remake-one-item_SPEC.md §5. 스위치(FOMS_REMAKE_ENABLED)가 꺼져 있어도 막는다.
관리자 강제 완료(뚫기)는 다른 업무 문처럼 넘어가되, 같은 거래에서 재시공 건을 닫아 열린 채 남기지 않는다.
이름 · 주소는 지어낸 것.
"""
from __future__ import annotations

import datetime
import importlib.util
from pathlib import Path

import pytest

from db import db_session
from foms.services.orders import remake_state as rs
from models import Order, OrderEvent
from tests.domains.test_cs_complete_from_measure_board import _cs_quest, _login, _make_order, _make_user

_TOOL_PATH = Path(__file__).resolve().parents[2] / "tools" / "ops" / "bulk_complete_past_construction.py"


@pytest.fixture(autouse=True)
def _switch_off(monkeypatch):
    monkeypatch.setenv(rs.FLAG, "false")   # 완료 막기는 스위치와 상관없다


def _open_remake(order: Order) -> int:
    sd = dict(order.structured_data or {})
    sd["remake"] = {"current_cycle_id": "c1", "cycles": [{"cycle_id": "c1", "status": rs.MADE}]}
    order.structured_data = sd
    order.remake_status = rs.MADE
    db_session.commit()
    return int(order.id)


def _reload(oid: int) -> Order:
    db_session.expire_all()
    return db_session.get(Order, oid)


def _completed_events(oid: int) -> int:
    return db_session.query(OrderEvent).filter(
        OrderEvent.order_id == oid,
        OrderEvent.event_type.in_(("CS_COMPLETED", "REGIONAL_ORDER_COMPLETED"))).count()


def _regional_with_remake(stage: str = "CONSTRUCTION") -> int:
    order = _make_order(stage, status="SCHEDULED", structured_data=_cs_quest(False))
    order.is_regional = True
    return _open_remake(order)


def test_regional_complete_blocked_while_remake_open(client):
    _login(client, _make_user("remake_gate_regional"))
    oid = _regional_with_remake()
    resp = client.post(f"/api/orders/{oid}/cs/complete", json={})
    assert resp.status_code == 409, resp.get_json()
    body = resp.get_json()
    assert body["code"] == rs.REMAKE_ACTIVE_CODE and "재시공" in body["message"]
    saved = _reload(oid)
    assert saved.erp_stage_code == "CONSTRUCTION" and saved.remake_status == rs.MADE
    assert _completed_events(oid) == 0


def test_cs_complete_blocked_while_remake_open(client):
    _login(client, _make_user("remake_gate_cs"))
    oid = _open_remake(_make_order("CS", structured_data=_cs_quest(True)))
    resp = client.post(f"/api/orders/{oid}/cs/complete", json={})
    assert resp.status_code == 409 and resp.get_json()["code"] == rs.REMAKE_ACTIVE_CODE
    assert _reload(oid).erp_stage_code == "CS"


def test_regional_complete_without_remake_still_completes(client):
    """대조군 — 재시공 건이 닫혀 있으면 지금처럼 완료된다."""
    _login(client, _make_user("remake_gate_regional_ok"))
    order = _make_order("CONSTRUCTION", status="SCHEDULED", structured_data=_cs_quest(False))
    order.is_regional = True
    sd = dict(order.structured_data)
    sd["remake"] = {"current_cycle_id": "c1", "cycles": [{"cycle_id": "c1", "status": rs.CLOSED}]}
    order.structured_data = sd
    db_session.commit()
    oid = int(order.id)
    resp = client.post(f"/api/orders/{oid}/cs/complete", json={})
    assert resp.status_code == 200, resp.get_json()
    assert _reload(oid).erp_stage_code == "COMPLETED"


def test_status_route_override_completes_and_closes_remake(client):
    """일반 상태 변경을 관리자가 뚫어 완료로 넘기면 재시공 문도 뚫은 것으로 남고 건이 닫힌다."""
    _login(client, _make_user("remake_gate_status", role="ADMIN"))
    oid = _open_remake(_make_order("CS", structured_data=_cs_quest(True)))
    plain = client.post("/api/update_order_status", json={"order_id": oid, "status": "COMPLETED"})
    assert plain.status_code == 409 and _reload(oid).remake_status == rs.MADE
    resp = client.post("/api/update_order_status", json={
        "order_id": oid, "status": "COMPLETED", "admin_override": True, "override_reason": "현장 확인 끝"})
    assert resp.status_code == 200, resp.get_json()
    saved = _reload(oid)
    assert saved.erp_stage_code == "COMPLETED" and saved.remake_status is None
    cycle = rs.current_cycle(saved.structured_data)
    assert cycle["status"] == rs.CLOSED and cycle["transitions"][-1]["payload"]["note"] == "관리자 강제 완료"
    used = db_session.query(OrderEvent).filter_by(order_id=oid, event_type="ADMIN_OVERRIDE_USED").one()
    assert rs.REMAKE_ACTIVE_CODE in used.payload["gates"]


def test_stage_override_without_admin_axis_is_blocked(client):
    _login(client, _make_user("remake_gate_override_mgr", role="MANAGER"))
    oid = _open_remake(_make_order("CS", structured_data=_cs_quest(True)))
    resp = client.post(f"/api/orders/{oid}/workflow/stage-override",
                       json={"to_stage": "COMPLETED", "reason": "정리", "confirm": True})
    assert resp.status_code == 409, resp.get_json()
    assert resp.get_json()["code"] == rs.REMAKE_ACTIVE_CODE
    saved = _reload(oid)
    assert saved.erp_stage_code == "CS" and saved.remake_status == rs.MADE


def test_stage_override_admin_completes_and_closes_remake(client):
    _login(client, _make_user("remake_gate_override_admin", role="ADMIN"))
    oid = _open_remake(_make_order("CONSTRUCTION", structured_data=_cs_quest(True)))
    resp = client.post(f"/api/orders/{oid}/workflow/stage-override", json={
        "to_stage": "COMPLETED", "reason": "정리", "confirm": True,
        "admin_override": True, "override_reason": "정리"})
    assert resp.status_code == 200, resp.get_json()
    saved = _reload(oid)
    assert saved.erp_stage_code == "COMPLETED" and saved.remake_status is None
    assert rs.open_cycle(saved.structured_data) is None


# ── 밤 자동 완료 도구: plan 뒤에 재시공이 접수된 주문 ────────────────────────
@pytest.fixture(scope="module")
def tool():
    spec = importlib.util.spec_from_file_location("bulk_complete_past_construction_remake_gate", _TOOL_PATH)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


class _FakeCursor:
    """apply_one 의 잠금 조회 한 번만 답하는 커서 — 쓰기(UPDATE · INSERT)가 오면 실패한다."""

    def __init__(self, row: dict):
        self.row, self.sql = row, []

    def execute(self, sql, params=None):
        assert not sql.lstrip().upper().startswith(("UPDATE", "INSERT")), sql
        self.sql.append(sql)

    def fetchone(self):
        return self.row


def test_bulk_tool_apply_rechecks_remake_under_lock(tool):
    cur = _FakeCursor({"status": "CONSTRUCTION", "erp_stage_code": "CONSTRUCTION", "as_axis_status": None,
                       "remake_status": rs.RECEIVED, "structured_data": {"workflow": {"stage": "CONSTRUCTION"}}})
    item = {"order_id": 7, "observed_status": "CONSTRUCTION", "observed_stage": "CONSTRUCTION",
            "observed_as_axis": None, "mode": "main", "customer_name": "가"}
    out = tool.apply_one(cur, item, actor_user_id=1, now=datetime.datetime(2026, 12, 16), reason="시험")
    assert out == "skipped:remake_open" and len(cur.sql) == 1
    assert "remake_status" in cur.sql[0]
