"""단계 강제 변경(regress)이 도면 단계로 되돌릴 때 확정 도면을 다시 여는 뒷일(2026-12-22 운영 #6060).

:mod:`foms.services.orders.stage_override` 가 500줄 문턱에 닿아 따로 둔다.
"""
from __future__ import annotations

from typing import Any

from foms.services.orders.confirm_drawing_gate import effective_drawing_status
from foms.services.orders.drawing_gate_followups import invalidate_customer_confirmation

__all__ = ["reopen_confirmed_drawing"]


def reopen_confirmed_drawing(
    sd: dict[str, Any], *, reason: str, user_id: Any, user_name: str, at: str
) -> bool:
    """도면 단계(또는 그 앞)로 되돌릴 때 확정(CONFIRMED) 도면을 '수정 요청됨'(RETURNED)으로 연다(regress 전용).

    확정 그대로 두면 '도면 단계 + 도면 확정' 이라 도면 작업실 기본 목록이 확정 주문으로 보고 빼 버려
    도면팀 눈에서 사라진다(2026-12-22 운영 #6060 — 생산까지 간 주문을 고치려고 도면으로 되돌렸는데 안 보임).
    영업 [수정 요청] 과 같은 모양(``drawing_status=RETURNED`` + 이력 ``REQUEST_REVISION``)으로 남겨
    도면팀이 고쳐 [반영 완료] 뒤 다시 전달 → 영업 받음 → 고객컨펌 → 생산의 평소 흐름을 그대로 타게 한다.

    ``sd`` 는 셸 복사본 — 이력 리스트는 새로 만들어 재대입한다(원본 제자리 수정 금지).

    :returns: 열었으면 True.
    """
    if effective_drawing_status(sd) != "CONFIRMED":
        return False
    sd["drawing_status"] = "RETURNED"
    drawing = sd.get("drawing")
    if isinstance(drawing, dict) and str(drawing.get("status") or "").strip():
        sd["drawing"] = {**drawing, "status": "RETURNED"}
    history = list(sd.get("drawing_transfer_history") or [])
    entry = {
        "action": "REQUEST_REVISION",
        "by_user_id": user_id,
        "by_user_name": user_name or "",
        "at": at.replace("T", " ")[:19],
        "note": f"관리자가 도면 단계로 되돌림 — {reason}",
        "files": [],
        "files_count": 0,
        "target_drawing_keys": None,
        "target_drawing_numbers": None,
        "target_drawing_key": None,
        "target_drawing_number": None,
        "target_idents": None,
        "stage_override": True,
    }
    history.append(entry)
    invalidate_customer_confirmation(sd, entry)
    sd["drawing_transfer_history"] = history
    return True
