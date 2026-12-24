"""퀘스트 승인 CTA 문구 SSOT — 단계별 버튼 이름·확인 문장·단계 이동 여부.

승인 버튼을 그리는 화면이 여럿(모바일 주문 상세·큐 카드)이라 템플릿마다 조건을 두면
문구가 약속하는 결과와 실제 전이 규칙이 갈라진다. 다음 stage 판정은 전이 서비스의
:func:`stage_advance_target` 에 위임한다.
"""

from __future__ import annotations

from typing import Any

from foms.services.orders.confirm_drawing_gate import confirm_exit_block, normalize_stage_code
from foms.services.orders.erp_policy_constants import STAGE_LABELS
from foms.services.orders.final_drawing_gate import final_drawing_block
from foms.services.orders.quest_transition_service import (
    is_command_required_stage,
    stage_advance_target,
)

__all__ = ["approve_blocked_for", "build_approve_cta", "display_quest_title"]


# stage 코드 → 현재 작업 이름(퀘스트 제목). 단계를 넘기는 stage 의 버튼은 '{다음 단계} 단계로 넘기기'.
_QUEST_TASK_LABELS: dict[str, str] = {
    "RECEIVED": "접수 확인",
    "MEASURE": "실측 완료",
    "CONFIRM": "고객 컨펌 완료",
    "PRODUCTION": "생산 확인",
    "CS": "CS 확인",
    "AS": "AS 확인",
}

# 단계를 실제로 옮기는 stage 의 확인 문구(첫 줄). 나머지는 아래에서 "기록만" 문구로 만든다.
_QUEST_APPROVE_CONFIRM_HEADS: dict[str, str] = {
    "RECEIVED": "주문 접수 확인을 마치고 실측 단계로 넘길까요?",
    "MEASURE": "실측을 완료하고 도면 단계로 넘길까요?",
    "CONFIRM": "고객 컨펌을 완료하고 생산 단계로 넘길까요?",
    "CS": "CS 확인을 마치고 완료 단계로 넘길까요?",
}

# _STAGE_ADVANCE 밖이지만 최종 승인이 단계를 옮기는 stage — CS 는 승인 라우트가 완료 정본
# 서비스(complete_order_as_cs)를 같은 tx 로 부른다(CS-AUTO-COMPLETE-01).
_APPROVE_COMPLETES_STAGE: dict[str, str] = {"CS": "COMPLETED"}


def _done_label(label: str | None, stage_label: str) -> str:
    """승인이 끝난 quest 에 붙는 완료 배지 문구. 작업 이름이 이미 '완료' 로 끝나면 그대로 쓴다."""
    if label and label.endswith("완료"):
        return label
    return f"{label or stage_label} 완료"


def display_quest_title(stage_code: str | None, stored_title: str | None) -> str:
    """화면 제목 — 이름표가 있으면 그것, 없으면 저장된 title(빈 문자열로 떨어뜨리지 않는다)."""
    return _QUEST_TASK_LABELS.get(stage_code or "") or (stored_title or "")


def _order_confirm_context(order: Any) -> str:
    """확인 대화상자 끝에 붙일 '누구의 어느 주문인지' 한 줄. 없으면 빈 문자열."""
    parts: list[str] = []
    name = str(getattr(order, "customer_name", "") or "").strip()
    if name:
        parts.append(name)
    order_id = getattr(order, "id", None)
    if order_id:
        parts.append(f"#{order_id}")
    return " / ".join(parts)


def approve_blocked_for(user: Any, cta: dict[str, Any]) -> bool:
    """도면 게이트에 막힌 CTA 에서 이 사용자의 버튼을 숨길까 — 비관리자면 True.

    ADMIN 은 버튼을 유지한다(경고 모양 버튼 → 409 → 사유 시트로 뚫기, 2a-2 화면 규칙).
    """
    if not cta.get("approve_blocked"):
        return False
    return str(getattr(user, "role", "") or "").strip().upper() != "ADMIN"


def build_approve_cta(stage_code: str | None, order: Any, *, sd: Any = None) -> dict[str, Any]:
    """승인 버튼 문구·확인 문장·단계 이동 여부를 한 곳에서 만든다.

    문구가 약속하는 결과와 실제 전이 규칙이 갈라지지 않도록 다음 stage 판정은
    :func:`stage_advance_target` (전이 서비스의 ``_STAGE_ADVANCE``)에 위임한다.

    :param stage_code: 영문 stage 코드.
    :param order: 확인 문구에 넣을 고객명/주문번호 출처 Order.
    :param sd: 도면 게이트 판정용 structured_data. 고객컨펌(한글 단계 포함)이고 도면이 수령
        확정이 아니거나 최종 도면을 다 올리지 않았으면 ``approve_blocked=True``·``approve_blocked_reason`` 을 더한다(서버 승인
        라우트와 같은 :func:`confirm_exit_block` · :func:`final_drawing_block`). ``None`` 이면 막지 않는다(확인 문구만 쓰는 호출).
    :returns: ``task_label`` (현재 작업 이름, 없으면 None), ``approve_label`` (없으면 None =
        버튼 미노출), ``approve_confirm``,
        ``advances_stage``, ``next_stage_label``, ``command_required``,
        ``done_label`` (승인이 끝난 quest 의 완료 배지 문구 — 항상 채운다),
        ``retransition_label``·``retransition_confirm`` (완료 quest 를 다음 단계로 다시
        넘기는 버튼 문구·확인 문장 — 승인 버튼과 같다. 단계를 옮기지 않는 stage 는 빈 문자열).
    """
    gated = sd is not None and normalize_stage_code(stage_code) == "CONFIRM"
    # 확정 뒤엔 최종 도면을 다 올렸는지도 본다(2026-12-15 — 승인 라우트와 같은 판정).
    block = (confirm_exit_block(sd) or final_drawing_block(order, sd=sd, stage="CONFIRM")) if gated else None
    gate = {"approve_blocked": block is not None,
            "approve_blocked_reason": block.reason if block is not None else ""}
    command_required = is_command_required_stage(stage_code)
    label = None if command_required else _QUEST_TASK_LABELS.get(stage_code or "")
    stage_label = STAGE_LABELS.get(stage_code or "", stage_code or "")
    done_label = _done_label(label, stage_label)
    if not label:
        return {
            "task_label": None,
            "approve_label": None,
            "approve_confirm": "",
            "advances_stage": False,
            "next_stage_label": "",
            "command_required": command_required,
            "done_label": done_label,
            "retransition_label": "",
            "retransition_confirm": "",
            **gate,
        }

    next_stage_code = stage_advance_target(stage_code) or _APPROVE_COMPLETES_STAGE.get(stage_code or "")
    next_stage_label = STAGE_LABELS.get(next_stage_code, next_stage_code or "")
    approve_label = f"{next_stage_label} 단계로 넘기기" if next_stage_code else label

    if next_stage_code:
        head = _QUEST_APPROVE_CONFIRM_HEADS.get(
            stage_code or "", f"{stage_label} 확인을 마치고 {next_stage_label} 단계로 넘길까요?"
        )
    else:
        # 단계를 옮기지 않는 stage(생산·AS): 승인 기록만 남는다는 사실을 그대로 말한다.
        head = f"{stage_label} 확인을 기록할까요?\n단계는 '{stage_label}' 그대로 유지됩니다."

    context_line = _order_confirm_context(order)
    confirm = f"{head}\n\n{context_line}" if context_line else head

    # 재전이 버튼 = 승인 버튼과 같은 이름·확인창(2026-09-23). 단계를 옮기지 않는 stage 는 비운다.
    retransition_label = approve_label if next_stage_code else ""
    retransition_confirm = confirm if next_stage_code else ""
    return {
        "task_label": label,
        "approve_label": approve_label,
        "approve_confirm": confirm,
        "advances_stage": bool(next_stage_code),
        "next_stage_label": next_stage_label,
        "command_required": command_required,
        "done_label": done_label,
        "retransition_label": retransition_label,
        "retransition_confirm": retransition_confirm,
        **gate,
    }
