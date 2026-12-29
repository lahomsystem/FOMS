"""도면 작업실 목록 줄의 '생산 넘김' 배지 값 — 이미 읽은 structured_data 로만 계산한다(추가 쿼리 없음).

고객컨펌 단계이고 도면이 확정(CONFIRMED)된 주문만 대상이다. 협력사 주문은 서버 게이트와 같게 뺀다.
판정은 ``final_drawing_gate.final_drawing_progress`` 한 함수를 그대로 쓴다(화면 == 서버).
"""
from __future__ import annotations

from typing import Any

from foms.services.auth.partner_scope import awaiting_partner_approval
from foms.services.orders.confirm_drawing_gate import effective_drawing_status, is_confirm_stage
from foms.services.orders.final_drawing_gate import final_drawing_progress

HANDOVER_WAITING_LABEL = "최종 도면 기다림"
HANDOVER_READY_LABEL = "생산 넘김 준비됨"


def handover_badge_fields(order: Any, sd: Any, stage_code: Any) -> dict[str, str]:
    """목록 줄에 달 생산 넘김 배지 칸 값.

    Args:
        order: 주문 행(협력사 판정).
        sd: 이미 읽은 ``structured_data``.
        stage_code: 줄이 이미 아는 주 단계.

    Returns:
        ``handover_badge``(``'waiting'`` / ``'ready'`` / 빈 문자열)와 ``handover_badge_label``.
    """
    none = {"handover_badge": "", "handover_badge_label": ""}
    if not is_confirm_stage(stage_code) or effective_drawing_status(sd) != "CONFIRMED":
        return none
    if awaiting_partner_approval(order, sd):
        return none
    if final_drawing_progress(sd)["ready"]:
        return {"handover_badge": "ready", "handover_badge_label": HANDOVER_READY_LABEL}
    return {"handover_badge": "waiting", "handover_badge_label": HANDOVER_WAITING_LABEL}
