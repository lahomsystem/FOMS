"""AS 로 보내는 단계 강제 변경의 드문 갈래가 옛 코드와 같은지 견준다."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from foms.api.orders import stage_override_targets as old
from foms.areas.order_stage.service import override_targets as new

TARGETS = ["AS_RECEIVED", "AS", "AS_COMPLETED", "MEASURE", "DELETED", "", None, " as "]
STATES = ["NONE", "RECEIVED", "IN_PROGRESS", "COMPLETED"]


def _plan(module: Any, current: str, to_code: str, from_stage: str) -> tuple[Any, ...]:
    try:
        plan = module._as_plan(current, to_code, "사유", from_stage)
    except module.OverrideTargetError as error:
        return ("거절", str(error), error.status, getattr(error, "code", None))
    return ("명령", *((func.__name__, dict(kwargs)) for func, kwargs in plan))


@pytest.mark.parametrize("from_stage", ["", "MEASURE"])
@pytest.mark.parametrize("to_code", TARGETS[:3])
@pytest.mark.parametrize("current", STATES)
def test_same_commands_for_every_state(current: str, to_code: str, from_stage: str) -> None:
    assert _plan(new, current, to_code, from_stage) == _plan(old, current, to_code, from_stage)


@pytest.mark.parametrize("sd", [{}, {"workflow": {"stage": "MEASURE"}}, {"as": {"status": "RECEIVED"}}])
@pytest.mark.parametrize("to_code", TARGETS)
def test_same_as_target_check(to_code: Any, sd: dict[str, Any]) -> None:
    order = SimpleNamespace(structured_data=sd, status="RECEIVED", erp_stage_code="MEASURE")
    assert new.as_axis_same(order, to_code) == old.as_axis_same(order, to_code)


def _apply(module: Any) -> tuple[Any, ...]:
    order = SimpleNamespace(id=1, structured_data={}, status="RECEIVED")
    try:
        module.apply_as_target(None, order, to_code="AS", override=SimpleNamespace(reason="사유", actor_id=1),
                               expected_version=3, data={})
    except module.OverrideTargetError as error:
        return str(error), error.status, error.code
    return ("지나감",)


def test_version_number_is_refused_when_commands_cannot_take_it(monkeypatch: pytest.MonkeyPatch) -> None:
    for module in (old, new):
        monkeypatch.setattr(module, "_as_commands_accept_expected_version", lambda: False)
    answer = _apply(new)
    assert answer == _apply(old)
    assert answer[1:] == (409, "IF_MATCH_UNSUPPORTED_TARGET")
