"""다른 코드가 보류를 읽는 법."""

from __future__ import annotations

import copy
from datetime import timedelta
from types import SimpleNamespace
from typing import Any

import pytest

import foms.areas.order_rules.service.state_axes as new_axes
import foms.areas.order_rules.service.transition_commands as new_engine
import foms.areas.production_steps.service.auto_advance as new_advance
import foms.services.orders.order_transition_service as old_engine
import foms.services.orders.state_axes as old_axes
import foms.services.production.auto_advance as old_advance
from foms.core.clock import now_utc_naive
from foms.services.order_hold.reasons import STAFF_REASONS, STAGE_NAMES, STAGE_TEAMS
from foms.services.order_hold.scope import SOME, hold_scope
from foms.services.order_hold.shown import show_hold
from tests.areas.order_hold.scene import SHOE, Scene, day, ok


@pytest.mark.parametrize("axes", [old_axes, new_axes], ids=["옛 코드", "새 코드"])
def test_partial_hold_does_not_become_the_order_status(axes: Any) -> None:
    hold: dict[str, Any] = {"active": True, "items": [SHOE]}
    order = SimpleNamespace(status="DRAWING", deleted_at=None, is_erp_order=True,
                            structured_data={"workflow": {"stage": "DRAWING", "hold": hold}})
    assert axes.read_hold(order) == "HELD" and hold_scope(order.structured_data) == SOME
    assert axes.legacy_status_projection(axes.read_state_axes(order)) == "DRAWING"
    del hold["items"]
    assert axes.legacy_status_projection(axes.read_state_axes(order)) == "ON_HOLD"


@pytest.mark.parametrize("apply_hold", [old_engine._apply_hold, new_engine.apply_hold], ids=["옛 코드", "새 코드"])
def test_engine_gives_back_the_status_it_covered(apply_hold: Any) -> None:
    sd = {"workflow": {"hold": {"active": True, "status_before": "AS_RECEIVED"}}}
    order = SimpleNamespace(status="ON_HOLD", structured_data=copy.deepcopy(sd))
    apply_hold(sd, order, "NONE", actor_user_id=1, now=now_utc_naive(), reason=None)
    assert order.status == "AS_RECEIVED" and not sd["workflow"]["hold"]["active"]


def test_night_move_skips_a_partial_hold(scene: Scene) -> None:
    assert new_advance.common_skip_reason(scene.order, ("PRODUCTION",)) is None
    ok(scene.hold(items=[SHOE]))
    assert new_advance.common_skip_reason(scene.order, ("PRODUCTION",)) == "on_hold"
    assert old_advance.skip_reason(scene.order) == "on_hold"


def test_overdue_and_days_are_counted() -> None:
    held_at = (now_utc_naive() - timedelta(days=3)).isoformat()
    shown = show_hold({"workflow": {"hold": {"active": True, "held_at": held_at, "check_date": day(-1)}}}, "ON_HOLD")
    assert shown and (shown["days"], shown["is_overdue"]) == (3, True)
    assert show_hold({}, "DRAWING") is None


def test_reason_tables_cover_every_stage() -> None:
    assert set(STAFF_REASONS) == set(STAGE_NAMES) == set(STAGE_TEAMS)
