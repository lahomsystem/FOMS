"""part_steps_sync.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

from typing import Any, Iterable, Optional

from foms.areas.production_base.schemas.part_steps_sync import STEP_EVENT, StepChange
from foms.areas.production_base.schemas.steps import STEP_VIA_PART_MARKS
from foms.services.datetime_kst import now_utc_naive

#: 이벤트 payload · 공정 칸 ``via`` — 공정 칸을 사람이 아니라 파트 카드 동기화가 바꿨다는 표지.
VIA_PART_MARKS = STEP_VIA_PART_MARKS


def step_event_rows(order_id: int, changes: Iterable[StepChange], *, actor_user_id: Optional[int],
                    trigger: Optional[str] = None, actor_name: Optional[str] = None) -> list[dict[str, Any]]:
    """``PRODUCTION_STEP_CHECKED`` 이벤트 줄(칸마다 하나, payload ``via: 'part_marks'``).

    ``actor_name`` 을 주면 payload ``by_name``(누른 사람 이름 스냅샷 — 바뀐 기록 목록이 사용자 표를 다시 읽지 않게)."""
    now = now_utc_naive()
    rows = []
    for change in changes:
        payload = {"key": change.key, "done": change.done, "domain": "PRODUCTION_DOMAIN", "action": STEP_EVENT,
                   "via": VIA_PART_MARKS}
        if actor_name:
            payload["by_name"] = actor_name
        if trigger:
            payload["trigger"] = trigger
        rows.append({"order_id": int(order_id), "event_type": STEP_EVENT, "payload": payload,
                     "created_by_user_id": actor_user_id, "created_at": now})
    return rows


def step_change_body(order_id: int, change: StepChange) -> dict[str, Any]:
    """응답 ``order_step`` 한 칸."""
    return {"order_id": int(order_id), "key": change.key, "done": change.done}
