"""단계를 옮기지 못할 때 전이 엔진이 내는 오류. 부르는 쪽은 ``status_code`` 를 HTTP 상태로 쓴다."""

from __future__ import annotations

from typing import Optional

from foms.core.own_words import SpokenError
from foms.services.orders.items_construction_gate import ItemsConstructionOpen


class TransitionError(SpokenError):
    """전이 계약 위반의 베이스(호출자는 ``status_code`` 로 HTTP 매핑)."""

    status_code = 409
    error_code = "TRANSITION_ERROR"


class UnknownTransitionCommandError(TransitionError):
    """registry 에 없는 command_id. silent no-op 금지 — 명시적 거부(422)."""

    status_code = 422
    error_code = "UNKNOWN_TRANSITION_COMMAND"
    words = "처리하지 못했습니다. 잠시 뒤 다시 해 주세요."


class InvalidTransitionError(TransitionError):
    """command 이 이 from/to 를 허용하지 않음(비인접 전이·잘못된 target). 409."""

    status_code = 409
    error_code = "INVALID_TRANSITION"
    words = "지금 단계에서는 할 수 없습니다. 화면을 새로 고친 뒤 다시 해 주세요."


class StageConflictError(TransitionError):
    """actual axis 값이 caller 의 expected-from 과 불일치. 409(상태 불변)."""

    status_code = 409
    error_code = "STAGE_CONFLICT"
    words = "그사이 이 주문의 상태가 바뀌었습니다. 화면을 새로 고친 뒤 다시 해 주세요."

    def __init__(self, axis: str, expected: Optional[str], actual: Optional[str]):
        super().__init__(
            f"{axis} expected-from {expected!r} but actual is {actual!r}."
        )
        self.axis = axis
        self.expected = expected
        self.actual = actual


class DrawingGateBlockedError(TransitionError):
    """고객컨펌→생산 전이 도면 방어선(2a-2) — 확정 전이면 DRAWING_STATUS, 최종 도면 덜 올림이면 FINAL_DRAWING_PENDING(2026-12-15). 409."""
    status_code = 409
    def __init__(self, message: str, code: str = "DRAWING_STATUS"):
        super().__init__(message)
        self.error_code = code


class ItemsConstructionOpenError(ItemsConstructionOpen, TransitionError):
    """부분 시공 중(남은 제품)인데 본 흐름을 CS · 완료로 옮기는 전이 — 잠금 아래 문지기(2단계 7절). 409."""
