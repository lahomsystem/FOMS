"""생산으로 넘어온 사건이 남지 않은 주문이 언제 넘어왔는지 남은 흔적으로 짐작한다."""

from __future__ import annotations

import datetime
from typing import Any, Iterable

from foms.services.erp_display import _ensure_dict

#: 생산과 그 뒤 단계. 이 묶음 **밖에서 안으로** 들어온 때가 생산에 넘어온 때다. 생산과 시공 사이의 이동은 치지 않는다.
DOWNSTREAM_STAGES: frozenset[str] = frozenset({"생산", "PRODUCTION", "시공", "CONSTRUCTION"})

#: 단계를 옮기며 ``from`` · ``to`` 를 남기는 이벤트.
STAGE_MOVE_EVENT_TYPES = ("STAGE_CHANGED", "STAGE_OVERRIDE", "CUSTOMER_CONFIRMED", "PRODUCTION_STARTED")

#: 생산 안에서만 움직일 때 남기는 이벤트 — 제작 완료 · 완료 취소 · 수정 제작.
INNER_MOVE_EVENT_TYPES = ("PRODUCTION_COMPLETED", "PRODUCTION_COMPLETE_REVERTED", "PRODUCTION_REWORK_STARTED")

#: 생산과 시공 사이를 오갈 수도 있는 이벤트. ``PRODUCTION_STARTED`` 는 회차만 열고 단계 시각을 바꾸지 않아 뺀다.
_PLAIN_MOVES = ("STAGE_CHANGED", "STAGE_OVERRIDE")


def _payload(event: Any) -> dict[str, Any]:
    """이벤트 payload(dict 가 아니면 빈 dict)."""
    return event.payload if isinstance(event.payload, dict) else {}


def _is_inner_move(event: Any) -> bool:
    """생산 · 시공 안에서만 단계를 옮긴 사건인지."""
    if event.event_type in INNER_MOVE_EVENT_TYPES:
        return True
    payload = _payload(event)
    return (event.event_type in _PLAIN_MOVES and payload.get("from") in DOWNSTREAM_STAGES
            and payload.get("to") in DOWNSTREAM_STAGES)


def _last_exit(events: Iterable[Any]) -> datetime.datetime | None:
    """생산 · 시공에서 밖으로 나간 마지막 때(없으면 None)."""
    times = [e.created_at for e in events
             if e.event_type in STAGE_MOVE_EVENT_TYPES and e.created_at is not None
             and _payload(e).get("from") in DOWNSTREAM_STAGES and _payload(e).get("to") not in DOWNSTREAM_STAGES]
    return max(times) if times else None


def _row_time(row: dict[str, Any]) -> datetime.datetime | None:
    """단계 기록 한 줄의 ``updated_at`` 을 시간대 없는 UTC 로 읽는다. 읽을 수 없으면 None."""
    raw = row.get("updated_at")
    if not isinstance(raw, str) or not raw.strip():
        return None
    try:
        parsed = datetime.datetime.fromisoformat(raw.strip())
    except ValueError:
        return None
    if parsed.tzinfo is not None:
        parsed = parsed.astimezone(datetime.timezone.utc).replace(tzinfo=None)
    return parsed


def _first_row_after_outside(structured_data: Any) -> datetime.datetime | None:
    """``workflow.history`` 에서 마지막 바깥 단계 줄 뒤에 처음 나오는 생산 · 시공 줄의 때. 없으면 None."""
    workflow = _ensure_dict(structured_data).get("workflow")
    rows = workflow.get("history") if isinstance(workflow, dict) else None
    rows = [r for r in rows if isinstance(r, dict) and r.get("stage")] if isinstance(rows, list) else []
    outside = [i for i, r in enumerate(rows) if r["stage"] not in DOWNSTREAM_STAGES]
    for row in rows[(outside[-1] + 1) if outside else 0:]:
        when = _row_time(row)
        if when is not None:
            return when
    return None


def entered_by_traces(order: Any, events: list[Any]) -> datetime.datetime | None:
    """생산으로 넘어온 때를 짐작한다(시간대 없는 UTC). 흔적이 하나도 없으면 None.

    ``events`` 에는 :data:`STAGE_MOVE_EVENT_TYPES` 와 :data:`INNER_MOVE_EVENT_TYPES` 가 모두 들어 있어야 한다.
    """
    last_exit = _last_exit(events)

    def _in_this_stay(when: datetime.datetime | None) -> bool:
        return when is not None and (last_exit is None or when > last_exit)

    inner = [e.created_at for e in events if _is_inner_move(e) and _in_this_stay(e.created_at)]
    if not inner:  # 안쪽 이동이 없으면 마지막 단계 쓰기가 곧 넘어온 때
        return getattr(order, "erp_stage_updated_at", None) or getattr(order, "created_at", None)
    first_row = _first_row_after_outside(getattr(order, "structured_data", None))
    return min([min(inner)] + ([first_row] if _in_this_stay(first_row) else []))  # 단계 기록과 첫 안쪽 이동 가운데 이른 쪽
