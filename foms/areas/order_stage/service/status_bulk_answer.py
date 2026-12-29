"""여러 주문의 단계를 바꾼 뒤 돌려줄 답. 못 바꾼 주문을 까닭별로 모으고 안내 글을 짓는다."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from foms.areas.order_rules.service.stage_moves import AS_OVERLAY_BLOCK_MESSAGE, OVERRIDE_BLOCK_MESSAGE
from foms.areas.order_rules.service.status_constants import STATUS
from foms.areas.order_stage.service.admin_override import (
    GATE_COMMAND_REQUIRED,
    GATE_OVERRIDE_BLOCK,
    GATE_STEPS_INCOMPLETE,
    GATE_USE_CS_COMPLETE,
    Answer,
)
from foms.services.order_hold.gate import HOLD_CONFIRM

OVERRIDE_REQUIRED = "blocked_override_required"
AS_ORDERS = "blocked_as_orders"
USE_CS_COMPLETE = "blocked_use_cs_complete"
COMMAND_REQUIRED = "blocked_command_required"
UNPROMOTED_DRAFT = "blocked_unpromoted_draft"
STEPS_INCOMPLETE = "blocked_steps_incomplete"
ITEMS_OPEN = "blocked_items_construction_open"
COMPLETED = "blocked_completed"
AS_KEPT = "as_overlay_kept"
_HELD = "blocked_hold"

#: 답에 싣는 목록의 이름과 차례.
LISTS = (
    OVERRIDE_REQUIRED, AS_ORDERS, USE_CS_COMPLETE, COMMAND_REQUIRED, UNPROMOTED_DRAFT, STEPS_INCOMPLETE,
    ITEMS_OPEN, COMPLETED, AS_KEPT,
)

#: 뚫지 않아 막힌 문마다 주문을 담을 목록.
LIST_OF_GATE = {
    GATE_OVERRIDE_BLOCK: OVERRIDE_REQUIRED,
    GATE_COMMAND_REQUIRED: COMMAND_REQUIRED,
    GATE_STEPS_INCOMPLETE: STEPS_INCOMPLETE,
    GATE_USE_CS_COMPLETE: USE_CS_COMPLETE,
}

#: 권한이 모자라서가 아니라 먼저 할 일이 남아 막힌 것.
_NOT_READY = (COMMAND_REQUIRED, UNPROMOTED_DRAFT, STEPS_INCOMPLETE, ITEMS_OPEN, COMPLETED)

#: 목록이 비지 않았을 때 안내 글에 이어 붙이는 말. 적힌 차례대로 붙는다.
_NOTES = (
    (OVERRIDE_REQUIRED, "{count}건은 역행/건너뛰기로 차단됨. 「단계 강제 변경」을 사용하세요."),
    (AS_ORDERS, "AS 상태 {count}건 제외 — " + AS_OVERLAY_BLOCK_MESSAGE),
    (USE_CS_COMPLETE, "{count}건은 완료 경로가 달라 제외 — 주문의 [완료] 버튼(CS 완료)으로 처리하세요."),
    (COMMAND_REQUIRED, "{count}건은 전용 버튼으로만 넘길 수 있어 바꾸지 않았습니다."),
    (STEPS_INCOMPLETE, "{count}건은 검수까지 끝나지 않아 바꾸지 않았습니다"
                       " — 공정(재단 · 조립 · 검수)을 먼저 체크해 주세요."),
    (UNPROMOTED_DRAFT, "{count}건은 아직 저장하지 않은 초안이라 바꾸지 않았습니다."),
    (ITEMS_OPEN, "{count}건은 남은 제품 시공이 있어 바꾸지 않았습니다."),
    (COMPLETED, "{count}건은 이미 완료된 주문이라 바꾸지 않았습니다."),
    (AS_KEPT, "AS 접수 중인 {count}건은 단계만 바꿨습니다. AS 표시는 그대로 남습니다."),
)


@dataclass
class BulkResult:
    """한꺼번에 바꾼 결과. 바꾼 수와, 까닭별로 모은 주문."""

    updated: int = 0
    lists: dict[str, list[Any]] = field(default_factory=lambda: {name: [] for name in LISTS})
    #: 보류 중이라 먼저 물어볼 주문. 화면이 이 번호들에 ``hold_choice`` 를 붙여 다시 보낸다.
    held: list[dict[str, Any]] = field(default_factory=list)

    def any_of(self, *names: str) -> bool:
        """이 목록들 가운데 하나라도 주문이 들어 있는가."""
        return any(self.lists[name] for name in names)


def _message(result: BulkResult) -> str:
    """까닭마다 한 마디씩 이은 안내 글. 모두 그냥 바뀌었으면 빈 글이다."""
    notes = {name: text.format(count=len(result.lists[name])) for name, text in _NOTES if result.lists[name]}
    if OVERRIDE_REQUIRED in notes and result.updated == 0:
        notes[OVERRIDE_REQUIRED] = OVERRIDE_BLOCK_MESSAGE
    if result.held:
        as_kept = notes.pop(AS_KEPT, None)
        notes[_HELD] = f"{len(result.held)}건은 보류 중이라 바꾸지 않았습니다."
        if as_kept:
            notes[AS_KEPT] = as_kept
    return " ".join(notes.values())


def bulk_answer(result: BulkResult, new_status: str) -> Answer:
    """모은 결과로 ``(본문, 상태 번호)`` 를 만든다.

    하나라도 바꿨으면 성공이다. 하나도 못 바꿨으면 역행 · 건너뛰기나 AS 는 403, 먼저 할 일이 남은 것은
    409 다. 완료 단추로 해야 해서 뺀 주문뿐이면 성공으로 답하고 안내 글만 붙인다.
    """
    is_blocked = result.any_of(OVERRIDE_REQUIRED, AS_ORDERS, *_NOT_READY) or bool(result.held)
    success = result.updated > 0 or not is_blocked
    payload = {
        "success": success,
        "updated": result.updated,
        "new_status": new_status,
        "status_display": STATUS.get(new_status, new_status),
        **result.lists,
    }
    message = _message(result)
    if message:
        payload["message"] = message
    if result.held:
        payload[_HELD] = result.held
    if success:
        return payload, 200
    if result.held:
        payload["code"] = HOLD_CONFIRM
    not_ready = (result.any_of(*_NOT_READY) or bool(result.held)) and not result.any_of(OVERRIDE_REQUIRED)
    return payload, 409 if not_ready else 403
