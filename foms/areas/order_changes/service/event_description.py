"""바뀐 내역과 지나온 길에 보일 설명을 만든다."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from typing import Any

from foms.areas.order_changes.service.event_describe import (
    CONSTRUCTION_UNDONE_TEXTS,
    _describe_channel_push,
    _describe_item_construction_done,
    _describe_naver_claim_approve,
    _describe_naver_link_change,
    _describe_naver_return_reject,
    _describe_part_claim,
    _describe_quest_approval,
    _describe_remake,
)
from foms.areas.order_changes.service.event_words import (
    _empty_transition_label,
    _is_empty_display_value,
    _override_drawing_suffix,
    translate_admin_override_gates,
    translate_event_type_to_korean,
    translate_payload_field,
    translate_target_to_korean,
)
from foms.services.datetime_kst import format_datetime_kst


# 앞뒤 값 없이 늘 같은 말을 보이는 이벤트.
_FIXED_DESCRIPTIONS: dict[str, str] = {
    "PRODUCTION_COMPLETED": "제작을 완료 처리했습니다",
    "PRODUCTION_STARTED": "제작을 시작했습니다",
    "PRODUCTION_CANCELLED": "제작 시작을 취소했습니다 (제작 대기로 돌아감)",
    "CUSTOMER_CONFIRMED": "고객 컨펌을 완료해 생산 단계로 넘겼습니다",
    "CONSTRUCTION_COMPLETED": "시공을 완료 처리했습니다",
    "CONSTRUCTION_STAGE_RESTORED": "취소한 처리 앞 단계로 되돌렸습니다",
    "CONSTRUCTION_STARTED": "시공을 시작했습니다",
    "CS_COMPLETED": "CS를 완료 처리했습니다",
    "REGIONAL_ORDER_COMPLETED": "지방 주문을 완료 처리했습니다",
    "CS_STARTED": "CS를 시작했습니다",
    "AS_STARTED": "AS를 시작했습니다",
    "AS_COMPLETED": "AS를 완료 처리했습니다",
    "AS_RECEIVED": "AS를 접수했습니다",
    "MEASUREMENT_SCHEDULED": "실측 일정을 등록했습니다",
    "MEASUREMENT_COMPLETED": "실측을 완료했습니다",
    "MEASUREMENT_DATE_CHANGED": "실측 일정을 변경했습니다",
    "MEASUREMENT_VISIT_MARKED": "실측 방문을 체크했습니다",
    "MEASUREMENT_VISIT_UNMARKED": "실측 방문 체크를 해제했습니다",
    "CONSTRUCTION_DATE_CHANGED": "시공 일정을 변경했습니다",
    "SETTLEMENT_ISSUE_RAISED": "정산 이슈를 등록했습니다",
    "SETTLEMENT_DEDUCTION_VOIDED": "정산 차감을 취소했습니다",
    "AS_RECOMMENDATION_APPLIED": "AS 권고를 적용했습니다",
    "AS_RECOMMENDATION_CANCELLED": "AS 권고를 취소했습니다",
    "SHIPMENT_SCHEDULED": "출고 일정을 등록했습니다",
    "SHIPMENT_COMPLETED": "출고를 완료했습니다",
    "ORDER_CREATED": "주문을 생성했습니다",
    "ORDER_DRAFT_CREATED": "임시 주문(초안)을 생성했습니다",
    "ORDER_DRAFT_DISCARDED": "임시 주문(초안)을 버렸습니다",
    "ORDER_RESTORED": "휴지통에서 주문을 복원했습니다",
    "ORDER_UPDATED": "주문 정보를 수정했습니다",
    "order_updated": "주문 정보를 수정했습니다",
    "ORDER_DELETED": "주문을 삭제했습니다",
    "ASSIGNMENT_CHANGED": "담당자를 변경했습니다",
    "manager_changed": "담당자를 변경했습니다",
    "URGENT_CHANGED": "긴급 여부를 변경했습니다",
}


def _describe_stage_changed(event_type: str, before_kr: str, after_kr: str, payload: dict[str, Any]) -> str:
    """손으로 바꾼 단계."""
    return f"진행 단계를 '{before_kr}'에서 '{after_kr}'로 변경했습니다"


def _describe_stage_auto(event_type: str, before_kr: str, after_kr: str, payload: dict[str, Any]) -> str:
    """퀘스트가 끝나 저절로 바뀐 단계."""
    return f"퀘스트 완료로 인해 단계가 '{before_kr}'에서 '{after_kr}'로 자동 전환되었습니다"


def _describe_stage_override(event_type: str, before_kr: str, after_kr: str, payload: dict[str, Any]) -> str:
    """관리자가 손으로 단계를 옮긴 기록. 까닭이 있으면 같이 보여 준다."""
    reason = str(payload.get("reason") or "").strip()
    text = f"진행 단계를 '{before_kr}'에서 '{after_kr}'로 강제 변경했습니다"
    text = f"{text} (사유: {reason})" if reason else text
    # 확정 안 된 도면으로 생산 뒤에 넘긴 때만 도면 상태를 덧붙인다(되돌린 때에는 군말이다).
    return text + _override_drawing_suffix(payload) if payload.get("drawing_unconfirmed") else text


def _describe_admin_override(event_type: str, before_kr: str, after_kr: str, payload: dict[str, Any]) -> str:
    """관리자가 까닭을 적고 검사를 건너뛴 기록. 무엇을 왜 건너뛰었는지 한 줄에 보인다."""
    gates_kr = translate_admin_override_gates(payload)
    reason = str(payload.get("reason") or "").strip()
    return (
        "관리자가 검사를 건너뛰고 진행했습니다 "
        f"(건너뛴 검사: {gates_kr or '-'}, 사유: {reason or '-'})"
        f"{_override_drawing_suffix(payload)}"
    )


def _drawing_assignee_names(payload: dict[str, Any]) -> Any:
    """지정한 도면 담당자 이름. 이름 목록이 없으면 'after' 의 쉼표 글에서 뽑는다."""
    assignees = payload.get("assignee_names", [])
    if assignees:
        return assignees
    after_raw = payload.get("after")
    if not isinstance(after_raw, str):
        return assignees
    return [x.strip() for x in after_raw.split(",") if x.strip() and x.strip().lower() != "none"]


def _describe_drawing_assignee(event_type: str, before_kr: str, after_kr: str, payload: dict[str, Any]) -> str:
    """도면 담당자 지정."""
    assignees = _drawing_assignee_names(payload)
    if assignees:
        return f"도면 담당자를 {', '.join(assignees)}님으로 지정했습니다"
    return "도면 담당자를 지정했습니다"


def _describe_drawing_status(event_type: str, before_kr: str, after_kr: str, payload: dict[str, Any]) -> str:
    """도면 상태 변경."""
    return f"도면 상태를 '{before_kr}'에서 '{after_kr}'로 변경했습니다"


def _describe_construction_undone(event_type: str, before_kr: str, after_kr: str, payload: dict[str, Any]) -> str:
    """시공 탭에서 누른 처리를 취소한 기록."""
    action = str(payload.get("action") or "")
    return CONSTRUCTION_UNDONE_TEXTS.get(action, "시공 탭에서 누른 처리를 취소했습니다")


def _describe_as_cancelled(event_type: str, before_kr: str, after_kr: str, payload: dict[str, Any]) -> str:
    """AS 접수 취소. 까닭이 있으면 괄호에 붙인다."""
    reason = str(payload.get("reason") or "").strip()
    return f"AS 접수를 취소했습니다 ({reason})" if reason else "AS 접수를 취소했습니다"


def _describe_as_closed(event_type: str, before_kr: str, after_kr: str, payload: dict[str, Any]) -> str:
    """방문 없이 끝낸 AS. 까닭이 있으면 괄호에 붙인다."""
    reason = str(payload.get("reason") or "").strip()
    return f"방문 없이 AS 를 종료했습니다 ({reason})" if reason else "방문 없이 AS 를 종료했습니다"


def _describe_owner_team(event_type: str, before_kr: str, after_kr: str, payload: dict[str, Any]) -> str:
    """담당팀 변경."""
    to_team = translate_payload_field(event_type, "to", payload.get("to"))
    return f"담당팀을 '{to_team}'(으)로 변경했습니다" if to_team else "담당팀을 변경했습니다"


def _describe_change_reverted(event_type: str, before_kr: str, after_kr: str, payload: dict[str, Any]) -> str:
    """앞의 변경을 되돌린 기록."""
    return f"이전 변경사항을 되돌렸습니다 ({translate_target_to_korean(payload.get('target', ''))})"


# 이벤트 종류 → 설명을 만드는 함수. 넘기는 값은 (종류, 바뀌기 전, 바뀐 뒤, 딸린 값).
_DESCRIBERS: dict[str, Callable[[str, str, str, dict[str, Any]], str]] = {
    "QUEST_APPROVAL_CHANGED": lambda event_type, before_kr, after_kr, payload: _describe_quest_approval(payload),
    "STAGE_CHANGED": _describe_stage_changed,
    "STAGE_AUTO_TRANSITIONED": _describe_stage_auto,
    "STAGE_OVERRIDE": _describe_stage_override,
    "ADMIN_OVERRIDE_USED": _describe_admin_override,
    "DRAWING_ASSIGNEE_SET": _describe_drawing_assignee,
    "DRAWING_STATUS_CHANGED": _describe_drawing_status,
    "CONSTRUCTION_UNDONE": _describe_construction_undone,
    "AS_CANCELLED": _describe_as_cancelled,
    "AS_CLOSED_NO_VISIT": _describe_as_closed,
    "ITEM_CONSTRUCTION_DONE": lambda event_type, b, a, payload: _describe_item_construction_done(event_type, payload),
    "ITEM_CONSTRUCTION_DONE_UNDONE": lambda event_type, b, a, payload: _describe_item_construction_done(event_type, payload),
    "CONSTRUCTION_VISIT_DONE": lambda event_type, b, a, payload: _describe_item_construction_done(event_type, payload),
    "OWNER_TEAM_CHANGED": _describe_owner_team,
    "NAVER_ORDER_ATTACHED": lambda event_type, b, a, payload: _describe_naver_link_change(event_type, payload),
    "NAVER_ORDER_DETACHED": lambda event_type, b, a, payload: _describe_naver_link_change(event_type, payload),
    "NAVER_RETURN_REJECTED": lambda event_type, b, a, payload: _describe_naver_return_reject(payload),
    "NAVER_CANCEL_APPROVED": lambda event_type, b, a, payload: _describe_naver_claim_approve(event_type, payload),
    "NAVER_RETURN_APPROVED": lambda event_type, b, a, payload: _describe_naver_claim_approve(event_type, payload),
    "CHANNELTALK_PUSH": lambda event_type, b, a, payload: _describe_channel_push(payload),
    "CHANGE_REVERTED": _describe_change_reverted,
}


def _describe_field_change(target_kr: str, before_kr: str, after_kr: str) -> str:
    """따로 정한 말이 없는 이벤트는 바뀐 대상과 앞뒤 값으로 말을 만든다."""
    if target_kr and before_kr and after_kr:
        return f"{target_kr}를 '{before_kr}'에서 '{after_kr}'로 변경했습니다"
    if target_kr:
        return f"{target_kr} 변경"
    return "변경 이력"


def generate_change_description(
    event_type: str,
    target_kr: str,
    before_kr: str,
    after_kr: str,
    payload: dict[str, Any] | None,
) -> str:
    """이벤트 종류에 따라 이해하기 쉬운 설명을 만든다."""
    payload = payload or {}

    claim_text = _describe_part_claim(event_type, payload)
    if claim_text:
        return claim_text
    remake_text = _describe_remake(event_type, payload)
    if remake_text:
        return remake_text

    describer = _DESCRIBERS.get(event_type)
    if describer:
        return describer(event_type, before_kr, after_kr, payload)
    if event_type in _FIXED_DESCRIPTIONS:
        return _FIXED_DESCRIPTIONS[event_type]
    return _describe_field_change(target_kr, before_kr, after_kr)


def _resolve_payload_transition(
    event_type: str,
    payload: dict[str, Any],
) -> tuple[str | None, str | None]:
    """딸린 값에서 바뀌기 전과 뒤(from/to 또는 before/after)를 뽑아 우리말로 옮긴다."""
    from_key = "from" if "from" in payload else "before"
    to_key = "to" if "to" in payload else "after"
    from_present = from_key in payload
    to_present = to_key in payload
    from_raw = payload.get(from_key)
    to_raw = payload.get(to_key)

    if not from_present:
        from_label: str | None = None
    elif _is_empty_display_value(from_raw):
        from_label = _empty_transition_label(event_type)
    else:
        from_label = translate_payload_field(event_type, from_key, from_raw) or None

    if not to_present:
        to_label: str | None = None
    elif _is_empty_display_value(to_raw):
        to_label = _empty_transition_label(event_type)
    else:
        to_label = translate_payload_field(event_type, to_key, to_raw) or None

    return from_label, to_label


def format_timeline_meta(
    event_type: str,
    payload: dict[str, Any],
    *,
    actor_name: str | None = None,
    created_at: datetime | None = None,
) -> str:
    """휴대폰 화면과 WAM 의 지나온 길 줄에 붙는 누가 · 언제 · 무엇 한 줄."""
    parts: list[str] = []
    if actor_name:
        parts.append(actor_name)
    if created_at:
        parts.append(format_datetime_kst(created_at, "%Y-%m-%d %H:%M"))

    from_label, to_label = _resolve_payload_transition(event_type, payload)
    if from_label and to_label:
        parts.append(f"{from_label} → {to_label}")
    elif to_label:
        parts.append(to_label)
    elif from_label:
        parts.append(from_label)

    return " · ".join(p for p in parts if p)


def format_timeline_description(event_type: str, payload: dict[str, Any]) -> str:
    """WAM 의 지나온 길에 보일 '앞 -> 뒤' 설명. 값은 우리말로 옮긴다."""
    from_label, to_label = _resolve_payload_transition(event_type, payload)
    if from_label or to_label:
        left = from_label or "-"
        right = to_label or "-"
        return f"{left} -> {right}"

    if event_type == "CHANNELTALK_PUSH":
        return _describe_channel_push(payload)
    remake_text = _describe_remake(event_type, payload)
    if remake_text:
        return remake_text

    for key in ("message", "summary", "reason", "status", "value"):
        value = payload.get(key)
        if value not in (None, ""):
            return str(value)
    return translate_event_type_to_korean(event_type)
