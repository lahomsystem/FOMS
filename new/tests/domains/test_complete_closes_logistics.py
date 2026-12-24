"""완료되면 '설치예정 · 출고 대기' 물류 겹도 닫는다(설계서 docs/specs/2026-12-21-close-logistics-on-complete_SPEC.md).

운영 6367: 보드 체크리스트가 상태 칸에만 SCHEDULED 를 써 두었고, 시공 완료 뒤에도 상태 칸이 SCHEDULED 로
계산돼 완료 탭에서 빠졌다. 지방 완료만 닫던 것을 모든 완료로 넓힌다. 이름 · 주소 · 전화는 지어낸 값이다.
"""
from __future__ import annotations

import pytest

from db import db_session
from foms.services.orders.state_axes import read_logistics, read_main_stage
from models import Order
from tests.domains.test_construction_finish_completed import _attempt, _events, _login, _order, _reload, _user
from tests.domains.test_cs_complete_from_measure_board import _cs_quest, _make_order, _make_user


def _stuck(order_id: int, legacy_status: str) -> None:
    """옛 보드 쓰기처럼 상태 칸에만 물류 값을 적는다(logistics_status 는 비워 둔다)."""
    order = db_session.get(Order, order_id)
    order.status = legacy_status
    db_session.commit()
    assert read_logistics(order) == legacy_status


@pytest.mark.parametrize("legacy_status", ["SCHEDULED", "SHIPPED_PENDING"])
def test_construction_complete_closes_legacy_logistics(client, legacy_status) -> None:
    _login(client, _user())
    oid = _order("CONSTRUCTION")
    _stuck(oid, legacy_status)
    _attempt(oid)

    resp = client.post(f"/api/orders/{oid}/construction/complete", json={})
    assert resp.status_code == 200, resp.get_data(as_text=True)
    saved = _reload(oid)
    assert (saved.status, read_main_stage(saved), read_logistics(saved)) == ("COMPLETED", "COMPLETED", "NONE")
    assert saved.structured_data["shipment"]["logistics_status"] == "NONE"
    assert _events(oid).count("LOGISTICS_STATUS_CHANGED") == 1


def test_cs_complete_of_normal_order_closes_legacy_logistics(client) -> None:
    user = _make_user("logistics_close_cs")
    _login(client, user)
    order = _make_order("CS", status="SCHEDULED", structured_data=_cs_quest(approved=True))
    oid = order.id
    assert not order.is_regional

    resp = client.post(f"/api/orders/{oid}/cs/complete", json={})
    assert resp.status_code == 200, resp.get_data(as_text=True)
    saved = _reload(oid)
    assert (saved.status, read_main_stage(saved), read_logistics(saved)) == ("COMPLETED", "COMPLETED", "NONE")
    assert _events(oid).count("LOGISTICS_STATUS_CHANGED") == 1


def test_completion_without_logistics_adds_no_extra_event(client) -> None:
    """음성 대조군: 물류 겹이 없던 주문은 물류 전이를 남기지 않는다."""
    _login(client, _user())
    oid = _order("CONSTRUCTION")
    _attempt(oid)
    resp = client.post(f"/api/orders/{oid}/construction/complete", json={})
    assert resp.status_code == 200, resp.get_data(as_text=True)
    saved = _reload(oid)
    assert saved.status == "COMPLETED"
    assert "LOGISTICS_STATUS_CHANGED" not in _events(oid)


def test_blocked_completion_keeps_schedule_mark(client) -> None:
    """완료가 막히면(보류) 진행 중인 집의 '설치예정' 표시는 그대로 남는다."""
    _login(client, _user())
    oid = _order("CONSTRUCTION", held=True)
    _stuck(oid, "SCHEDULED")
    resp = client.post(f"/api/orders/{oid}/construction/complete", json={})
    assert resp.status_code == 409
    saved = _reload(oid)
    assert saved.status == "SCHEDULED" and read_logistics(saved) == "SCHEDULED"
    assert "LOGISTICS_STATUS_CHANGED" not in _events(oid)


def test_cleanup_script_closes_only_completed_stuck_orders() -> None:
    """정리 스크립트: 완료 + 물류 겹 남은 주문만 닫고, 진행 중인 집의 '설치예정'은 그대로 둔다."""
    from tools.ops import close_completed_logistics as script

    actor = _user(role="ADMIN", team="CS")
    done = _order("COMPLETED")
    _stuck(done, "SCHEDULED")
    active = _order("PRODUCTION")
    _stuck(active, "SCHEDULED")

    preview = script.run(db_session, apply=False)
    assert [r["order_id"] for r in preview["rows"]] == [done] and preview["closed"] == []
    assert _reload(done).status == "SCHEDULED"

    result = script.run(db_session, apply=True, actor_user_id=actor.id, order_id=done)
    assert result["closed"] == [done] and result["failed"] == []
    saved = _reload(done)
    assert (saved.status, read_logistics(saved)) == ("COMPLETED", "NONE")
    assert _events(done).count("LOGISTICS_STATUS_CHANGED") == 1
    assert _reload(active).status == "SCHEDULED"
    assert script.run(db_session, apply=False)["rows"] == []
