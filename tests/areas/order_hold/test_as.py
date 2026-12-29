"""보류한 채 AS 를 접수하고, 방문하고, 끝낸다."""

from __future__ import annotations

from typing import Any

import pytest

import foms.areas.order_rules.service.state_axes as new_axes
import foms.services.orders.state_axes as old_axes
from db import db_session
from models import User
from tests.areas.order_hold.moves import sign_in
from tests.areas.order_hold.scene import Scene, ok

pytestmark = pytest.mark.usefixtures("code")


def _as(scene: Scene, step: str, **body: Any) -> str:
    """AS 를 한 걸음 옮기고, 그 뒤의 상태 글을 준다."""
    db_session.get(User, scene.staff).role = "ADMIN"
    db_session.commit()
    sign_in(scene, scene.staff)
    answer = scene.client.post(f"/api/orders/{scene.id}/as/{step}", json=body)
    assert answer.status_code == 200, answer.get_json()
    return scene.order.status


def test_as_text_is_kept_through_a_hold(scene: Scene) -> None:
    scene.make("COMPLETED")
    received = _as(scene, "register", as_content="문짝 처짐")
    ok(scene.hold(reason="부품을 기다림"))
    assert scene.order.status == received == "AS_RECEIVED" and scene.saved["active"]
    visiting = _as(scene, "start", reason="방문", description="문짝 조정")
    assert visiting == "AS" and scene.saved["active"]
    ok(scene.free())
    assert scene.order.status == "AS" and not scene.saved["active"]


def test_an_as_registered_while_held_is_on_the_as_lists(scene: Scene) -> None:
    """시공이 덜 끝난 주문을 보류한 채 AS 를 접수했다. AS 가 끝나면 다시 보류로 읽히고, 풀면 AS 를 마친 주문이 된다."""
    scene.make("CONSTRUCTION")
    ok(scene.hold())
    assert _as(scene, "register", as_content="문짝 처짐") == "AS_RECEIVED"
    assert scene.saved["active"] and scene.show()["hold"]["scope"] == "all"
    assert _as(scene, "start", reason="방문", description="문짝 조정") == "AS"
    assert _as(scene, "complete", hold_choice="keep") == "ON_HOLD" and scene.saved["active"]
    ok(scene.free())
    assert scene.order.status == "AS_COMPLETED" and scene.show()["stage"] == "CONSTRUCTION"


def test_switch_off_covers_the_as_text_as_before(scene: Scene, monkeypatch: pytest.MonkeyPatch) -> None:
    scene.make("COMPLETED")
    _as(scene, "register", as_content="문짝 처짐")
    ok(scene.hold(reason="부품을 기다림"))
    monkeypatch.delenv("FOMS_ORDER_HOLD")
    for axes in (old_axes, new_axes):
        assert axes.legacy_status_projection(axes.read_state_axes(scene.order)) == "ON_HOLD"
