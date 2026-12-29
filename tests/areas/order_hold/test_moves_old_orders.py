"""단계나 보류가 온전히 적혀 있지 않은 주문을 넘길 때를 본다."""

from __future__ import annotations

from typing import Any

import pytest

from db import db_session
from foms.areas.order_rules.service import construction_finish as new_finish
from foms.services.order_hold.gate import ends_with_as
from foms.services.orders import construction_finish_service as old_finish
from foms.services.orders.state_axes import read_main_stage
from models import User
from tests.areas.order_hold.scene import Scene
from tests.support.session_login import login_user

FACTORY_ONLY = {"production": {"hold": {"active": True, "reason": "자재 없음"}}}


@pytest.mark.usefixtures("code")
@pytest.mark.parametrize("workflow", [{}, {"stage": "ON_HOLD"}])
def test_stage_follows_the_new_status(scene: Scene, workflow: dict[str, Any]) -> None:
    """단계를 모르는 옛 주문도 보류를 풀고 넘기면 넘긴 단계로 읽힌다."""
    scene.make(status="ON_HOLD", workflow=workflow)
    scene.order.is_erp_order = False
    db_session.commit()
    login_user(scene.client, db_session.get(User, scene.staff))
    answer = scene.client.post("/api/update_order_status", json={
        "order_id": scene.id, "status": "CONSTRUCTION", "hold_choice": "release"})
    assert answer.status_code == 200, answer.get_json()
    assert (scene.order.status, read_main_stage(scene.order)) == ("CONSTRUCTION", "CONSTRUCTION")


@pytest.mark.parametrize("finish", [old_finish, new_finish])
def test_factory_only_hold_is_not_closed_without_asking(
        app: Any, scene: Scene, finish: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    """AS 접수 앞의 시공 끝 처리는 물어볼 수 없으므로, 공장 보류만 켜진 주문도 완료로 닫지 않는다."""
    scene.make("CONSTRUCTION", **FACTORY_ONLY)
    order = scene.order
    assert not finish.can_close_main_flow(order)
    with app.test_request_context():
        assert not finish.close_before_as_register(db_session, scene.id, db_session.get(User, scene.staff))
    monkeypatch.delenv("FOMS_ORDER_HOLD")
    assert finish.can_close_main_flow(scene.order)


@pytest.mark.parametrize("remake, ends", [
    ({}, True), ({"current_cycle_id": "r1", "cycles": [{"cycle_id": "r1", "status": "RECEIVED"}]}, False)])
def test_open_remake_keeps_the_order_going_after_as(scene: Scene, remake: dict[str, Any], ends: bool) -> None:
    scene.make("CS", remake=remake)
    assert ends_with_as(scene.order) is ends
