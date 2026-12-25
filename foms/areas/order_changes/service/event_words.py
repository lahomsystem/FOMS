"""있었던 일의 종류와 값을 우리말로 옮긴다."""

from __future__ import annotations

from typing import Any

from foms.services.erp_policy import STAGE_LABELS, STAGE_NAME_TO_CODE
from foms.services.orders.team_labels import TEAM_LABELS

_STAGE_EVENT_TYPES = frozenset(
    {"STAGE_CHANGED", "STAGE_AUTO_TRANSITIONED", "STAGE_MANUAL_OVERRIDE", "STAGE_OVERRIDE"}
)

# 관리자가 건너뛴 검사(게이트) 코드를 사람 말로 옮긴 표(ADMIN-OVERRIDE-01).
# 화면 잣대 == 서버 잣대: 서버가 내는 게이트 코드와 키가 1:1 이다.
_ADMIN_OVERRIDE_GATE_LABELS: dict[str, str] = {
    "USE_CS_COMPLETE": "완료 경로",
    "QUEST_INCOMPLETE": "필수 승인",
    "HOLD_ACTIVE": "보류",
    "EVIDENCE_MISSING": "시공 증빙",
    "INVALID_STAGE": "단계 전제",
    "COMMAND_REQUIRED": "전용 버튼 경로",
    "DRAWING_STATUS": "도면 수령 전제",
    "DRAWING_REVISING": "도면 고치는 중",
    "AS_ACTIVE": "진행 중 AS",
    "OVERRIDE_BLOCK": "역행·건너뛰기 차단",
    "OVERRIDE_TARGET": "강제 변경 목표 제한",
    "STEPS_INCOMPLETE": "검수 끝 전제",
    "FINAL_DRAWING_PENDING": "최종 도면 올림 전제",
    "REMAKE_ACTIVE": "재시공 진행 중",
}


def translate_admin_override_gates(payload: dict[str, Any] | None) -> str:
    """건너뛴 검사 코드 목록을 한글 이름으로 이어 붙인다.

    ``gates`` 가 비어 있으면 처음 막은 ``gate`` 하나만 읽는다. 표에 없는 코드는
    코드 그대로 보여 준다(모르는 게이트를 조용히 지우지 않는다).
    """
    payload = payload or {}
    raw = payload.get("gates")
    codes: list[str] = []
    if isinstance(raw, (list, tuple)):
        codes = [str(x).strip() for x in raw if str(x).strip()]
    if not codes:
        one = str(payload.get("gate") or "").strip()
        if one:
            codes = [one]
    seen: set[str] = set()
    labels: list[str] = []
    for code in codes:
        if code in seen:
            continue
        seen.add(code)
        labels.append(_ADMIN_OVERRIDE_GATE_LABELS.get(code, code))
    return ", ".join(labels)


_EMPTY_DISPLAY_VALUES = frozenset({"", "none", "null"})

_DRAWING_STATUS_MAP: dict[str, str] = {
    # ERP uppercase codes (payload / structured_data)
    "PENDING": "작업중",
    "WAITING": "대기",
    "IN_PROGRESS": "진행중",
    "TRANSFERRED": "확정 대기",
    "RETURNED": "수정 요청됨",
    "CONFIRMED": "완료",
    "DONE": "완료",
    # Legacy lowercase codes
    "pending": "대기중",
    "sent": "전달됨",
    "confirmed": "확인완료",
    "revision_requested": "수정요청",
}

_APPROVAL_STATUS_MAP: dict[str, str] = {
    "not_approved": "미승인",
    "approved": "승인됨",
    "pending": "대기중",
    "rejected": "반려됨",
}
_APPROVAL_EVENT_TYPES = frozenset({"QUEST_APPROVAL_CHANGED"})
_ASSIGNEE_EVENT_TYPES = frozenset({"DRAWING_ASSIGNEE_SET", "ASSIGNMENT_CHANGED", "manager_changed"})


def _is_empty_display_value(value: Any) -> bool:
    """True when value is None, blank, or a string sentinel like 'None'."""
    if value in (None, ""):
        return True
    return str(value).strip().lower() in _EMPTY_DISPLAY_VALUES


def _lookup_status_map(value: Any, mapping: dict[str, str]) -> str:
    """Case-insensitive lookup for coded status strings."""
    text = str(value).strip()
    if not text:
        return ""
    return (
        mapping.get(text)
        or mapping.get(text.upper())
        or mapping.get(text.lower())
        or text
    )


def _translate_drawing_status(value: Any) -> str:
    """Drawing status code → Korean label (aligned with erp_display._drawing_status_label)."""
    return _lookup_status_map(value, _DRAWING_STATUS_MAP)


def _override_drawing_suffix(payload: dict[str, Any]) -> str:
    """강제 변경·관리자 뚫기 한 줄 끝에 붙일 '넘긴 순간의 도면 상태'(2a-2 Q5).

    고객컨펌 완료(CONFIRMED)이거나 기록 키가 없는 옛 이벤트면 빈 문자열.
    """
    if "drawing_status" not in payload:
        return ""
    code = str(payload.get("drawing_status") or "").strip().upper()
    if code == "CONFIRMED":
        return ""
    label = {"": "기록 없음", "NONE": "기록 없음", "TRANSFERRED": "고객컨펌 완료 전"}.get(code)
    return f" (도면: {label or _translate_drawing_status(code)})"


def _translate_approval_status(value: Any) -> str:
    """Quest approval code → Korean label."""
    if isinstance(value, bool):
        return "승인됨" if value else "미승인"
    if isinstance(value, dict):
        if value.get("approved"):
            return f"승인됨 ({value.get('approved_by_name', '담당자')})"
        return "미승인"
    return _lookup_status_map(value, _APPROVAL_STATUS_MAP)


def _empty_transition_label(event_type: str) -> str:
    """Label for null/empty before or after in timeline transitions."""
    return "없음"


def translate_target_to_korean(target: str) -> str:
    """영어 타겟을 한글로 변환."""
    target_map = {
        "workflow.stage": "진행 단계",
        "workflow.current_quest": "현재 퀘스트",
        "quests": "퀘스트",
        "quest.team_approvals": "팀 승인",
        "quest.assignee_approval": "담당자 승인",
        "assignments.drawing_assignee_user_ids": "도면 담당자",
        "drawings.status": "도면 상태",
        "production.completed": "제작 완료",
        "construction.completed": "시공 완료",
        "cs.completed": "CS 완료",
        "as.status": "AS 상태",
    }
    return target_map.get(target, target)


def translate_event_type_to_korean(event_type: str | None) -> str:
    """이벤트 타입 영문 코드를 한글 라벨로 변환."""
    labels = {
        "QUEST_APPROVAL_CHANGED": "퀘스트 승인",
        "QUEST_CREATED": "퀘스트 생성",
        "QUEST_UPDATED": "퀘스트 수정",
        "QUEST_COMPLETED": "퀘스트 완료",
        "STAGE_CHANGED": "단계 변경",
        "STAGE_AUTO_TRANSITIONED": "단계 자동 전환",
        "STAGE_MANUAL_OVERRIDE": "단계 수동 변경",  # 죽은 키 — 발행처 없음(2026-09-20). 실제 키는 STAGE_OVERRIDE.
        # 관리자 강제 단계 변경(stage_override.py)과 생산·보류·시공 증빙 이벤트 —
        # 미등재면 '기타 변경' 으로 뭉개져 타임라인에서 구분이 안 된다(2026-09-20 P2).
        "STAGE_OVERRIDE": "단계 강제 변경",
        # 관리자가 업무 게이트를 사유와 함께 건너뛴 기록(ADMIN-OVERRIDE-01).
        # 단계 이벤트가 아니라서 _STAGE_EVENT_TYPES 에는 넣지 않는다 —
        # 넣으면 타임라인에 실제로 밟지 않은 유령 단계 행이 생긴다.
        "ADMIN_OVERRIDE_USED": "관리자 강제 진행",
        "PRODUCTION_REWORK_STARTED": "수정 제작 시작",
        "PRODUCTION_COMPLETE_REVERTED": "제작 완료 취소",
        "PRODUCTION_HOLD_TOGGLED": "제작 보류 변경",
        "PRODUCTION_DRAWING_NOTE_SAVED": "생산 기록 저장",  # 도면 펜 기록(2026-11-28 §8)
        "PRODUCTION_DRAWING_NOTE_DELETED": "생산 기록 지움",
        "PRODUCTION_INSPECT_PHOTO_ADDED": "검수 사진 저장",
        "PRODUCTION_INSPECT_PHOTO_DELETED": "검수 사진 지움",
        "PRODUCTION_MATERIAL_SAVED": "자재 입력",  # 도면별 자재 입력(2026-12-17)
        "ORDER_HELD": "주문 보류",
        "ORDER_HOLD_RELEASED": "주문 보류 해제",
        "CONSTRUCTION_EVIDENCE_ADDED": "시공 증빙 등록",
        "DRAWING_STATUS_CHANGED": "도면 상태 변경",
        "DRAWING_RECEIPT_CONFIRMED": "고객컨펌 완료",
        "CONSTRUCTION_REWORKED": "시공 불가",
        "DRAWING_ASSIGNEE_SET": "도면 담당자 지정",
        "DRAWING_SENT": "도면 전달",
        "DRAWING_CONFIRMED": "도면 확인",
        "DRAWING_REVISION_REQUESTED": "도면 수정 요청",
        "PRODUCTION_STARTED": "제작 시작",
        "PRODUCTION_CANCELLED": "제작 취소",
        "CUSTOMER_CONFIRMED": "고객 컨펌 완료",
        "PRODUCTION_COMPLETED": "제작 완료",
        "PRODUCTION_DELAYED": "생산 지연",
        "CONSTRUCTION_STARTED": "시공 시작",
        "CONSTRUCTION_COMPLETED": "시공 완료",
        "CONSTRUCTION_SCHEDULED": "시공 예약",
        "CS_STARTED": "CS 시작",
        "CS_COMPLETED": "CS 완료",
        "REGIONAL_ORDER_COMPLETED": "지방 주문 완료",
        "CS_ISSUE_REPORTED": "CS 이슈 보고",
        "AS_STARTED": "AS 시작",
        "AS_COMPLETED": "AS 완료",
        "AS_RECEIVED": "AS 접수",
        "AS_CANCELLED": "AS 접수 취소",
        "AS_CLOSED_NO_VISIT": "AS 방문 없이 종료",
        "MEASUREMENT_SCHEDULED": "실측 예약",
        "MEASUREMENT_COMPLETED": "실측 완료",
        "MEASUREMENT_DATE_CHANGED": "실측 일정 변경",
        "MEASUREMENT_TIME_CHANGED": "실측 시간 변경",
        "MEASUREMENT_VISIT_MARKED": "실측 방문 체크",
        "MEASUREMENT_VISIT_UNMARKED": "실측 방문 체크 해제",
        # 제품마다 '시공 끝'(설계서 2026-11-21-item-construction-done 5.5). 단계 이벤트가 아니라서
        # _STAGE_EVENT_TYPES 에는 넣지 않는다 — 넣으면 타임라인에 밟지 않은 유령 단계 행이 생긴다.
        "ITEM_CONSTRUCTION_DONE": "제품 시공 끝",
        "ITEM_CONSTRUCTION_DONE_UNDONE": "제품 시공 끝 되돌림",
        "CONSTRUCTION_VISIT_DONE": "부분 시공 끝",
        "CONSTRUCTION_UNDONE": "시공 탭 처리 취소",
        "CONSTRUCTION_STAGE_RESTORED": "시공 처리 취소(단계 되돌림)",
        # 재시공(장 하나만 다시 만들기, 설계서 2026-12-16-remake-one-item §6 기록).
        "REMAKE_REGISTERED": "재시공 접수",
        "REMAKE_DECIDED": "재시공 처리 결정",
        "REMAKE_MAKING": "재시공 제작 시작",
        "REMAKE_MADE": "재시공 제작 완료",
        "REMAKE_VISIT_SET": "재시공 재방문 일정",
        "REMAKE_PAY_SET": "재시공 금액",
        "REMAKE_CANCELLED": "재시공 접수 취소",
        "CONSTRUCTION_DATE_CHANGED": "시공 일정 변경",
        "OWNER_TEAM_CHANGED": "담당팀 변경",
        "AS_RECOMMENDATION_APPLIED": "AS 권고 적용",
        "AS_RECOMMENDATION_CANCELLED": "AS 권고 취소",
        "SETTLEMENT_ISSUE_RAISED": "정산 이슈 등록",
        # 차감은 지우지 않고 취소 표시만 한다(FCOMM-01 §10.2). 미등재면 '기타 변경'.
        "SETTLEMENT_DEDUCTION_VOIDED": "정산 차감 취소",
        "SHIPMENT_SCHEDULED": "출고 예정",
        "SHIPMENT_COMPLETED": "출고 완료",
        "CHANGE_REVERTED": "변경 되돌림",
        "ORDER_CREATED": "주문 생성",
        "ORDER_DRAFT_CREATED": "임시 주문 생성",
        # 새 주문 화면 '버리기'(2026-10-05)와 휴지통 복원(정본 restore_order) — 미등재면 '기타 변경'.
        "ORDER_DRAFT_DISCARDED": "임시 주문 버림",
        "ORDER_RESTORED": "휴지통에서 복원",
        "ORDER_UPDATED": "주문 수정",
        "ORDER_DELETED": "주문 삭제",
        "ASSIGNMENT_CHANGED": "담당자 변경",
        "STATUS_CHANGED": "상태 변경",
        "FIELD_UPDATED": "필드 수정",
        "ALIMTALK_SENT": "알림톡 발송",
        "ALIMTALK_FAILED": "알림톡 실패",
        # 채널톡 PUSH(channel_integration._PUSH_EVENT_TYPE). 미등재면 '기타 변경' 으로
        # 떨어져 PUSH 를 보냈는지 이력에서 찾을 수 없었다(2026-09-23).
        "CHANNELTALK_PUSH": "채널톡 PUSH 발송",
        "MEASURE_SAME_DAY_ADDED": "당일 실측 긴급 알림",
        "COMMENT_ADDED": "메모 추가",
        "ATTACHMENT_ADDED": "첨부파일 추가",
        "ATTACHMENT_DELETED": "첨부파일 삭제",
        "ATTACHMENT_META_UPDATED": "첨부파일 정보 수정",
        "ATTACHMENT_RESTORED": "첨부파일 복구",
        "URGENT_CHANGED": "긴급 여부 변경",
        "PAYMENT_CHANGED": "금액 변경",
        # 네이버 수집분 붙이기·되돌리기 (스펙 2026-08-24 R3 = 08-19 §7 Q3 안 B).
        # 여기서 빼면 화면에 영문 코드가 아니라 아래 기본값 "기타 변경"이 뜬다 — 조용히
        # 다른 미등재 이벤트와 섞여 구분이 안 되므로 타입 추가 시 반드시 함께 등재한다.
        "NAVER_ORDER_ATTACHED": "네이버 수집분 연결",
        "NAVER_ORDER_DETACHED": "네이버 수집분 연결 해제",
        # 반품 거부(T8-S3). 워크벤치를 안 여는 담당자가 나중에 맥락을 읽는 자리다 —
        # 왜 이 주문의 반품이 안 받아들여졌는지는 주문 이력에만 남는다.
        "NAVER_RETURN_REJECTED": "네이버 반품 거부",
        # 승인 2종(T9). 거부만 이력에 남고 **환불은 안 남는 장부**가 되지 않게 함께 등재한다
        # — 돈이 나간 사실이 워크벤치 밖에서 읽히지 않으면 나중에 아무도 설명을 못 한다.
        "NAVER_CANCEL_APPROVED": "네이버 취소 승인",
        "NAVER_RETURN_APPROVED": "네이버 반품 승인",
        "manager_changed": "담당자 변경",
        "order_updated": "주문 수정",
    }
    key = (event_type or "").strip()
    return labels.get(key, "기타 변경")


def translate_reason_to_korean(
    reason: str,
    event_type: str = "",
    payload: dict[str, Any] | None = None,
) -> str:
    """시스템 reason 코드를 사람이 이해하기 쉬운 한글로 변환."""
    payload = payload or {}
    raw = str(reason or "").strip()
    if not raw:
        raw = str(payload.get("override_reason") or "").strip()
    if not raw and event_type == "STAGE_AUTO_TRANSITIONED":
        raw = "quest_approvals_complete"

    if not raw:
        return ""

    reason_map = {
        "quest_approvals_complete": "퀘스트 승인 조건이 충족되어 자동 전환되었습니다.",
        "all_approvals_complete": "모든 승인 조건이 충족되었습니다.",
        "auto_transition_rule_matched": "자동 단계 전환 규칙에 따라 처리되었습니다.",
        "manager_override": "관리자 권한으로 예외 처리되었습니다.",
        "emergency_override": "긴급 권한으로 예외 처리되었습니다.",
        "manual_update": "담당자가 수동으로 변경했습니다.",
    }
    if raw in reason_map:
        return reason_map[raw]

    if "_" in raw and raw.islower():
        return raw.replace("_", " ")
    return raw


def translate_stage_code(value: Any) -> str:
    """Stage code or Korean stage name → display label via STAGE_LABELS."""
    if value in (None, ""):
        return ""
    text = str(value).strip()
    if not text:
        return ""
    code = STAGE_NAME_TO_CODE.get(text, text)
    return STAGE_LABELS.get(code, text)


def translate_payload_field(event_type: str, field: str, value: Any) -> str:
    """Translate a timeline payload field (to/from/before/after) for display."""
    if _is_empty_display_value(value):
        if event_type in _ASSIGNEE_EVENT_TYPES or event_type in _APPROVAL_EVENT_TYPES:
            return _empty_transition_label(event_type)
        return ""

    if event_type in _STAGE_EVENT_TYPES and field in ("to", "from", "before", "after"):
        return translate_stage_code(value)

    if event_type == "OWNER_TEAM_CHANGED" and field in ("to", "from"):
        team_key = str(value).strip()
        return TEAM_LABELS.get(team_key, team_key)

    if event_type == "URGENT_CHANGED" and field in ("to", "from"):
        if isinstance(value, bool):
            return "긴급" if value else "일반"
        lowered = str(value).strip().lower()
        if lowered in ("true", "1", "yes"):
            return "긴급"
        if lowered in ("false", "0", "no"):
            return "일반"

    if event_type in _APPROVAL_EVENT_TYPES and field in ("to", "from", "before", "after"):
        return _translate_approval_status(value)

    if event_type in _ASSIGNEE_EVENT_TYPES and field in ("to", "from", "before", "after"):
        return str(value).strip()

    if event_type == "DRAWING_STATUS_CHANGED" and field in ("to", "from", "before", "after"):
        return _translate_drawing_status(value)

    if event_type in ("MEASUREMENT_DATE_CHANGED", "CONSTRUCTION_DATE_CHANGED"):
        return str(value).strip()

    return str(value).strip()


def translate_value_to_korean(target: str, value: Any) -> str:
    """값을 한글로 변환."""
    if _is_empty_display_value(value):
        return "없음"

    if isinstance(value, bool):
        return "완료" if value else "미완료"

    target_lower = target.lower()

    if "stage" in target_lower:
        return translate_stage_code(value)

    if "approval" in target_lower:
        return _translate_approval_status(value)

    if "assignee" in target_lower:
        return str(value).strip()

    if "drawing" in target_lower and "status" in target_lower:
        return _translate_drawing_status(value)

    return str(value)
