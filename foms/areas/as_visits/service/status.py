"""AS 한 건의 상태 이름을 정한다."""

from __future__ import annotations

from typing import Any, Dict, Optional

from foms.areas.as_visits.service.axis import AS_VALUES

# AS cycle 상태(§2.2 AS axis read-model). NONE 은 cycle 미보유.
AS_NONE = "NONE"
AS_RECEIVED = "RECEIVED"
AS_IN_PROGRESS = "IN_PROGRESS"
AS_COMPLETED = "COMPLETED"


def current_cycle(sd: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """``current_cycle_id`` 가 가리키는 현재 cycle dict(없으면 None)."""
    lifecycle = sd.get("as_lifecycle")
    if not isinstance(lifecycle, dict):
        return None
    current_id = lifecycle.get("current_cycle_id")
    cycles = lifecycle.get("cycles")
    if not current_id or not isinstance(cycles, list):
        return None
    return next(
        (c for c in cycles if isinstance(c, dict) and c.get("cycle_id") == current_id),
        None,
    )


def cycle_status(cycle: Optional[Dict[str, Any]]) -> str:
    """cycle 의 현재 상태 projection(마지막 transition ``to``, 없으면 RECEIVED, cycle 없으면 NONE)."""
    if not isinstance(cycle, dict):
        return AS_NONE
    transitions = cycle.get("transitions")
    if isinstance(transitions, list) and transitions:
        last = transitions[-1]
        if isinstance(last, dict):
            to = str(last.get("to") or "").strip()
            if to in AS_VALUES:
                return to
    return AS_RECEIVED
