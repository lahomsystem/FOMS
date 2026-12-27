"""휴대폰에서 지워도 되는 주문인지 가린다."""

from __future__ import annotations

from typing import Any

from foms.areas.order_rules.service.policy_request import user_can
from foms.areas.order_rules.service.timeline import STATUS_TO_STAGE

POLICY_ID = "ORDER_SOFT_DELETE"
GUARD_FREE = "free"
GUARD_WARN = "warn"
GUARD_BLOCKED = "blocked"

_STAGE_GUARD: dict[str, str] = {
    "RECEIVED": GUARD_FREE,
    "MEASURE": GUARD_FREE,
    "DRAWING": GUARD_FREE,
    "CONFIRM": GUARD_WARN,
    "PRODUCTION": GUARD_WARN,
    "CONSTRUCTION": GUARD_WARN,
    "CS": GUARD_BLOCKED,
    "COMPLETED": GUARD_BLOCKED,
}

_GUARD_LABEL: dict[str, str] = {
    GUARD_FREE: "",
    GUARD_WARN: "이미 진행 중인 주문입니다. 삭제하면 생산·시공 일정 화면에서 사라져요.",
    GUARD_BLOCKED: "완료·AS 단계 주문은 PC에서만 삭제할 수 있어요.",
}

#: 화면에 되돌리기 버튼을 띄워 두는 시간(초). 서버는 시간을 따지지 않는다. 되살릴 권한은 PC 휴지통과 같다.
UNDO_WINDOW_SECONDS = 5


def stage_guard_for_order(order: Any) -> dict[str, str]:
    """주문이 어느 단계인지 보고 휴대폰에서 지워도 되는지 가린다.

    단계 칸을 먼저 보고, 비어 있으면 상태 칸으로 단계를 짐작한다.
    모르는 단계면 막지는 않고 이유를 적게 한다(warn).

    Args:
        order: 주문. ``erp_stage_code`` 와 ``status`` 를 읽는다.

    Returns:
        ``{"level": free|warn|blocked, "label": 안내문, "stage": 단계 코드}``.
    """
    stage = str(getattr(order, "erp_stage_code", None) or "").strip().upper()
    if not stage:
        stage = STATUS_TO_STAGE.get(str(getattr(order, "status", None) or "").strip().upper(), "")
    stage = STATUS_TO_STAGE.get(stage, stage)
    level = _STAGE_GUARD.get(stage, GUARD_WARN)
    return {"level": level, "label": _GUARD_LABEL[level], "stage": stage}


def build_mobile_delete_context(order: Any, user: Any) -> dict[str, Any]:
    """휴대폰 주문 상세가 쓰는 값(지울 권한 · 단계 판정 · 판 번호). 지울 때 서버가 보는 것과 같은 함수로 정한다."""
    return {
        "can": bool(user_can(POLICY_ID, user)),
        "guard": stage_guard_for_order(order),
        "version": int(getattr(order, "mutation_version", None) or 1),
    }
