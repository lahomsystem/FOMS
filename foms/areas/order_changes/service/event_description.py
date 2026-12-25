"""바뀐 내역과 지나온 길에 보일 설명을 만든다."""

from __future__ import annotations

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


def generate_change_description(
    event_type: str,
    target_kr: str,
    before_kr: str,
    after_kr: str,
    payload: dict[str, Any] | None,
) -> str:
    """이벤트 타입에 따라 이해하기 쉬운 설명 생성."""
    payload = payload or {}

    claim_text = _describe_part_claim(event_type, payload)
    if claim_text:
        return claim_text
    remake_text = _describe_remake(event_type, payload)
    if remake_text:
        return remake_text

    if event_type == "QUEST_APPROVAL_CHANGED":
        return _describe_quest_approval(payload)

    if event_type == "STAGE_CHANGED":
        return f"진행 단계를 '{before_kr}'에서 '{after_kr}'로 변경했습니다"

    if event_type == "STAGE_AUTO_TRANSITIONED":
        return f"퀘스트 완료로 인해 단계가 '{before_kr}'에서 '{after_kr}'로 자동 전환되었습니다"

    if event_type == "STAGE_OVERRIDE":
        # 관리자가 손으로 단계를 옮긴 기록 — 사유가 있으면 같이 보여 준다.
        reason = str(payload.get("reason") or "").strip()
        text = f"진행 단계를 '{before_kr}'에서 '{after_kr}'로 강제 변경했습니다"
        text = f"{text} (사유: {reason})" if reason else text
        # 미확정 도면으로 생산 이후에 넘긴 경우만 도면 상태를 덧붙인다(역행 등은 소음).
        return text + _override_drawing_suffix(payload) if payload.get("drawing_unconfirmed") else text

    if event_type == "ADMIN_OVERRIDE_USED":
        # 관리자가 사유를 적고 업무 게이트를 건너뛴 기록. 무엇을 건너뛰었는지와
        # 사유를 한 줄에 함께 보여 준다(D4: 이력에서 한눈에 보여야 한다).
        gates_kr = translate_admin_override_gates(payload)
        reason = str(payload.get("reason") or "").strip()
        return (
            "관리자가 검사를 건너뛰고 진행했습니다 "
            f"(건너뛴 검사: {gates_kr or '-'}, 사유: {reason or '-'})"
            f"{_override_drawing_suffix(payload)}"
        )

    if event_type == "DRAWING_ASSIGNEE_SET":
        assignees = payload.get("assignee_names", [])
        if not assignees:
            after_raw = payload.get("after")
            if isinstance(after_raw, str):
                assignees = [
                    x.strip()
                    for x in after_raw.split(",")
                    if x.strip() and x.strip().lower() != "none"
                ]
        if assignees:
            return f"도면 담당자를 {', '.join(assignees)}님으로 지정했습니다"
        return "도면 담당자를 지정했습니다"

    if event_type == "DRAWING_STATUS_CHANGED":
        return f"도면 상태를 '{before_kr}'에서 '{after_kr}'로 변경했습니다"

    if event_type == "PRODUCTION_COMPLETED":
        return "제작을 완료 처리했습니다"
    if event_type == "PRODUCTION_STARTED":
        return "제작을 시작했습니다"
    if event_type == "PRODUCTION_CANCELLED":
        return "제작 시작을 취소했습니다 (제작 대기로 돌아감)"
    if event_type == "CUSTOMER_CONFIRMED":
        return "고객 컨펌을 완료해 생산 단계로 넘겼습니다"
    if event_type == "CONSTRUCTION_COMPLETED":
        return "시공을 완료 처리했습니다"
    if event_type == "CONSTRUCTION_UNDONE":
        return CONSTRUCTION_UNDONE_TEXTS.get(str((payload or {}).get("action") or ""), "시공 탭에서 누른 처리를 취소했습니다")
    if event_type == "CONSTRUCTION_STAGE_RESTORED":
        return "취소한 처리 앞 단계로 되돌렸습니다"
    if event_type == "CONSTRUCTION_STARTED":
        return "시공을 시작했습니다"
    if event_type == "CS_COMPLETED":
        return "CS를 완료 처리했습니다"
    if event_type == "REGIONAL_ORDER_COMPLETED":
        return "지방 주문을 완료 처리했습니다"
    if event_type == "CS_STARTED":
        return "CS를 시작했습니다"
    if event_type == "AS_STARTED":
        return "AS를 시작했습니다"
    if event_type == "AS_COMPLETED":
        return "AS를 완료 처리했습니다"
    if event_type == "AS_RECEIVED":
        return "AS를 접수했습니다"
    if event_type == "AS_CANCELLED":
        cancel_reason = str(payload.get("reason") or "").strip()
        return f"AS 접수를 취소했습니다 ({cancel_reason})" if cancel_reason else "AS 접수를 취소했습니다"
    if event_type == "AS_CLOSED_NO_VISIT":
        close_reason = str(payload.get("reason") or "").strip()
        return f"방문 없이 AS 를 종료했습니다 ({close_reason})" if close_reason else "방문 없이 AS 를 종료했습니다"
    if event_type == "MEASUREMENT_SCHEDULED":
        return "실측 일정을 등록했습니다"
    if event_type == "MEASUREMENT_COMPLETED":
        return "실측을 완료했습니다"
    if event_type == "MEASUREMENT_DATE_CHANGED":
        return "실측 일정을 변경했습니다"
    if event_type == "MEASUREMENT_VISIT_MARKED":
        return "실측 방문을 체크했습니다"
    if event_type == "MEASUREMENT_VISIT_UNMARKED":
        return "실측 방문 체크를 해제했습니다"
    if event_type in ("ITEM_CONSTRUCTION_DONE", "ITEM_CONSTRUCTION_DONE_UNDONE", "CONSTRUCTION_VISIT_DONE"):
        return _describe_item_construction_done(event_type, payload)
    if event_type == "CONSTRUCTION_DATE_CHANGED":
        return "시공 일정을 변경했습니다"
    if event_type == "OWNER_TEAM_CHANGED":
        to_team = translate_payload_field(event_type, "to", payload.get("to"))
        return f"담당팀을 '{to_team}'(으)로 변경했습니다" if to_team else "담당팀을 변경했습니다"
    if event_type == "SETTLEMENT_ISSUE_RAISED":
        return "정산 이슈를 등록했습니다"
    if event_type == "SETTLEMENT_DEDUCTION_VOIDED":
        return "정산 차감을 취소했습니다"
    if event_type == "AS_RECOMMENDATION_APPLIED":
        return "AS 권고를 적용했습니다"
    if event_type == "AS_RECOMMENDATION_CANCELLED":
        return "AS 권고를 취소했습니다"
    if event_type == "SHIPMENT_SCHEDULED":
        return "출고 일정을 등록했습니다"
    if event_type == "SHIPMENT_COMPLETED":
        return "출고를 완료했습니다"

    if event_type in ("NAVER_ORDER_ATTACHED", "NAVER_ORDER_DETACHED"):
        return _describe_naver_link_change(event_type, payload)

    if event_type == "NAVER_RETURN_REJECTED":
        return _describe_naver_return_reject(payload)

    if event_type in ("NAVER_CANCEL_APPROVED", "NAVER_RETURN_APPROVED"):
        return _describe_naver_claim_approve(event_type, payload)

    if event_type == "CHANNELTALK_PUSH":
        return _describe_channel_push(payload)

    if event_type == "CHANGE_REVERTED":
        return f"이전 변경사항을 되돌렸습니다 ({translate_target_to_korean(payload.get('target', ''))})"

    if event_type == "ORDER_CREATED":
        return "주문을 생성했습니다"
    if event_type == "ORDER_DRAFT_CREATED":
        return "임시 주문(초안)을 생성했습니다"
    if event_type == "ORDER_DRAFT_DISCARDED":
        return "임시 주문(초안)을 버렸습니다"
    if event_type == "ORDER_RESTORED":
        return "휴지통에서 주문을 복원했습니다"
    if event_type in ("ORDER_UPDATED", "order_updated"):
        return "주문 정보를 수정했습니다"
    if event_type == "ORDER_DELETED":
        return "주문을 삭제했습니다"
    if event_type in ("ASSIGNMENT_CHANGED", "manager_changed"):
        return "담당자를 변경했습니다"
    if event_type == "URGENT_CHANGED":
        return "긴급 여부를 변경했습니다"

    if target_kr and before_kr and after_kr:
        return f"{target_kr}를 '{before_kr}'에서 '{after_kr}'로 변경했습니다"
    if target_kr:
        return f"{target_kr} 변경"
    return "변경 이력"


def _resolve_payload_transition(
    event_type: str,
    payload: dict[str, Any],
) -> tuple[str | None, str | None]:
    """Extract from/to (or before/after) with Korean labels when applicable."""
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
    """Human-readable meta line for mobile/WAM timeline rows."""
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
    """WAM-style from → to description with Korean field values."""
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
