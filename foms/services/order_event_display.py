"""Order event display SSOT — Korean labels for timeline and change logs."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from foms.services.datetime_kst import format_datetime_kst
from foms.services.erp_policy import STAGE_LABELS, STAGE_NAME_TO_CODE
from foms.services.orders.team_labels import TEAM_LABELS

__all__ = [
    "TEAM_LABELS",
    "translate_target_to_korean",
    "translate_event_type_to_korean",
    "translate_reason_to_korean",
    "translate_value_to_korean",
    "translate_stage_code",
    "translate_payload_field",
    "generate_change_description",
    "format_timeline_meta",
    "format_timeline_description",
    "translate_admin_override_gates",
]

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
        "ORDER_HOLD_CHANGED": "보류 더 기다리기",
        "ORDER_HOLD_ITEMS_RELEASED": "제품 보류 해제",
        "ORDER_HOLD_KEPT": "보류한 채 넘김",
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


#: 채널톡 PUSH 종류(payload ``push_kind``) → 화면 버튼과 같은 이름.
#: 발송 기록 칩(static/js/orders/erp-send-trace.js)과 같은 표기를 쓴다.
_CHANNEL_PUSH_KIND_LABELS: dict[str, str] = {
    "measurement": "영발 PUSH",
    "measure_room": "실측 PUSH",
    "drawing": "발주 PUSH",
    "drawing_room": "도면방 PUSH",
    "estimate": "견적서 PUSH",
    "as": "AS PUSH",
}


def _describe_channel_push(payload: dict[str, Any]) -> str:
    """채널톡 PUSH 1건을 "어느 방으로 보냈나(재전송인지)" 문장으로 만든다.

    Args:
        payload: 이벤트 payload(``push_kind``·``is_resend``).

    Returns:
        사람이 읽는 한 문장.
    """
    kind = str(payload.get("push_kind") or "").strip()
    label = _CHANNEL_PUSH_KIND_LABELS.get(kind, "PUSH")
    if payload.get("is_resend"):
        return f"채널톡 {label}를 다시 보냈습니다(재전송)"
    return f"채널톡 {label}를 보냈습니다"


def _describe_naver_link_change(event_type: str, payload: dict[str, Any]) -> str:
    """네이버 수집분 연결·해제를 "무엇이 얼마" 문장으로 만든다 (스펙 2026-08-24 R3).

    08-19 §3.3 이 약속한 문장이다. 없으면 변경 로그 행이 기본값 "변경 이력"으로 떨어져
    무엇이 붙었는지 사람이 알 수 없다.

    Args:
        event_type: ``NAVER_ORDER_ATTACHED`` 또는 ``NAVER_ORDER_DETACHED``.
        payload: 이벤트 payload(``relation``·``external_order_no``·
            ``product_order_count``·``amount_total``).

    Returns:
        사람이 읽는 한 문장.
    """
    relation = str(payload.get("relation") or "").strip()
    relation_kr = {"ADDON": "추가결제", "REPAY": "재결제"}.get(relation, "수집분")
    order_no = str(payload.get("external_order_no") or "").strip()
    try:
        count = int(payload.get("product_order_count") or 0)
        amount = int(payload.get("amount_total") or 0)
    except (TypeError, ValueError):
        count, amount = 0, 0
    head = f"네이버 {relation_kr}"
    if order_no:
        head = f"{head} 주문 {order_no}"
    tail = ("을 이 주문에 연결했습니다" if event_type == "NAVER_ORDER_ATTACHED"
            else "의 연결을 해제했습니다")
    return f"{head} {count}건 · {amount:,}원{tail}"


def _describe_naver_return_reject(payload: dict[str, Any]) -> str:
    """반품 거부를 "몇 건에 무슨 말을 보냈나" 문장으로 만든다 (T8-S3).

    **보낸 문장을 그대로 싣는다.** 요약하면 이 줄이 쓸모를 잃는다 — 나중에 분쟁이 오면
    필요한 것은 "거부했다"가 아니라 **구매자가 받은 그 문장**이다.

    Args:
        payload: 이벤트 payload(``reason``·``external_order_no``·``product_order_count``).

    Returns:
        사람이 읽는 한 문장.
    """
    order_no = str(payload.get("external_order_no") or "").strip()
    reason = str(payload.get("reason") or "").strip()
    try:
        count = int(payload.get("product_order_count") or 0)
    except (TypeError, ValueError):
        count = 0
    head = "네이버 반품 요청을 거부했습니다"
    if order_no:
        head = f"네이버 주문 {order_no} 의 반품 요청을 거부했습니다"
    if count:
        head = f"{head} ({count}건)"
    return f"{head} — 보낸 문장: “{reason}”" if reason else head


def _describe_naver_claim_approve(event_type: str, payload: dict[str, Any]) -> str:
    """취소·반품 **승인**을 "몇 건에 얼마가 환불됐나" 문장으로 만든다 (T9).

    거부(:func:`_describe_naver_return_reject`)와 짝이다. 거부는 보낸 **문장**이 핵심이고
    승인은 **돈이 나갔다**는 사실이 핵심이라, 싣는 값이 다르다 — 승인에는 구매자에게 가는
    문장 자체가 없다(네이버 규격이 본문을 받지 않는다).

    Args:
        event_type: ``NAVER_CANCEL_APPROVED`` 또는 ``NAVER_RETURN_APPROVED``.
        payload: 이벤트 payload(``external_order_no``·``product_order_count``).

    Returns:
        사람이 읽는 한 문장.
    """
    kind = "취소" if event_type == "NAVER_CANCEL_APPROVED" else "반품"
    order_no = str(payload.get("external_order_no") or "").strip()
    try:
        count = int(payload.get("product_order_count") or 0)
    except (TypeError, ValueError):
        count = 0
    head = f"네이버 {kind} 요청을 승인했습니다"
    if order_no:
        head = f"네이버 주문 {order_no} 의 {kind} 요청을 승인했습니다"
    if count:
        head = f"{head} ({count}건)"
    return f"{head} — 환불이 확정됩니다"


_TEAM_APPROVAL_TARGET_PREFIX = "quest.team_approvals."


def _describe_quest_approval(payload: dict[str, Any]) -> str:
    """퀘스트 승인 이력 문장. 옛 기록(team·stage 없음)은 target·domain 에서 되살린다."""
    target = str(payload.get("target") or "")
    team = str(payload.get("team") or "").strip()
    if not team and target.startswith(_TEAM_APPROVAL_TARGET_PREFIX):
        team = target[len(_TEAM_APPROVAL_TARGET_PREFIX):].strip()
    stage = str(payload.get("stage") or "").strip()
    domain = str(payload.get("domain") or "")
    # 옛 담당자 방식의 domain 은 SALES_DOMAIN 처럼 단계가 아니라 팀 방식에서만 읽는다.
    if not stage and team and domain.endswith("_DOMAIN"):
        stage = domain[: -len("_DOMAIN")]
    stage_kr = STAGE_LABELS.get(STAGE_NAME_TO_CODE.get(stage, stage), "")
    if team:
        who = f"{TEAM_LABELS.get(team, team)}이 "
    elif target == "quest.assignee_approval":
        who = "담당자가 "
    else:
        who = ""
    what = f"{stage_kr} 단계를 확인했습니다" if stage_kr else "현재 작업을 확인했습니다"
    return f"{who}{what}"


def _short_day_label(raw: Any) -> str:
    """``2026-11-05`` → ``11/5``. 못 읽으면 빈 글."""
    try:
        day = datetime.strptime(str(raw or "").strip(), "%Y-%m-%d")
    except ValueError:
        return ""
    return f"{day.month}/{day.day}"


def _describe_item_construction_done(event_type: str, payload: dict[str, Any]) -> str:
    """제품마다 '시공 끝' 이벤트 3종의 한 줄 — 제품 이름 · 남은 시공 · 되돌린 이유를 함께 보여 준다."""
    raw_names = payload.get("names")
    names = " · ".join(str(n).strip() for n in raw_names if str(n).strip()) if isinstance(raw_names, list) else ""
    if event_type == "ITEM_CONSTRUCTION_DONE_UNDONE":
        name = str(payload.get("name") or "").strip()
        reason = str(payload.get("reason") or "").strip()
        text = f"{name} 시공 끝 표시를 되돌렸습니다" if name else "제품 시공 끝 표시를 되돌렸습니다"
        return f"{text} (사유: {reason})" if reason else text
    if event_type == "CONSTRUCTION_VISIT_DONE":
        # 나중에 이력을 읽어도 맞도록 "오늘" 대신 방문 날을 적는다 — "11/5 시공 끝 (화장대)".
        label = _short_day_label(payload.get("date"))
        head = f"{label} 시공 끝" if label else "시공 끝"
        text = f"{head} ({names})" if names else head
        remaining = str(payload.get("remaining_summary") or "").strip()
        return f"{text} — 남은 시공 {remaining}" if remaining else text
    return f"{names} 시공 끝을 표시했습니다" if names else "제품 시공 끝을 표시했습니다"


#: 기사님이 고르는 재시공 까닭 — remake_state.REASONS 와 같은 값.
CONSTRUCTION_UNDONE_TEXTS = {
    "start": "시공 시작을 취소했습니다",
    "visit": "오늘 시공 끝을 취소했습니다",
    "complete": "시공 완료를 취소했습니다",
    "fail": "시공 불가를 취소했습니다",
    "as": "AS 접수를 취소했습니다",
    "as_again": "추가AS 접수를 취소했습니다",
}

_REMAKE_REASON_KR = {"make": "제작 잘못", "drawing": "도면 잘못", "measure": "실측 잘못", "unknown": "모름"}
_REMAKE_FIXED_TEXT = {
    "REMAKE_MAKING": "재시공 장 제작을 시작했습니다",
    "REMAKE_MADE": "재시공 장 제작을 마쳤습니다",
    "REMAKE_VISIT_SET": "재시공 재방문 일정을 잡았습니다",
    "REMAKE_PAY_SET": "재시공 금액을 정했습니다",
    "REMAKE_CANCELLED": "재시공 접수를 취소했습니다",
}


def _describe_remake(event_type: str, payload: dict[str, Any]) -> str:
    """재시공 기록 한 줄 — "재시공 1회 — 상부장 2번 · 제작 잘못 · 사진 3장"(시안 Main 66-69줄). 재시공이 아니면 ""."""
    if event_type == "REMAKE_REGISTERED":
        raw = payload.get("items")
        parts = [str(n).strip() for n in raw if str(n or "").strip()] if isinstance(raw, list) else []
        reason = _REMAKE_REASON_KR.get(str(payload.get("reason") or ""), "")
        if reason:
            parts.append(reason)
        photos = payload.get("photo_count")
        if isinstance(photos, int) and photos > 0:
            parts.append(f"사진 {photos}장")
        no = payload.get("no")
        head = f"재시공 {no}회" if isinstance(no, int) and no > 0 else "재시공"
        return f"{head} — {' · '.join(parts)}" if parts else f"{head} 접수"
    if event_type == "REMAKE_DECIDED":
        if payload.get("route") == "factory":
            return "재시공 — 도면 그대로 공장으로 넘겼습니다"
        return "재시공 — 이 장 도면을 고치기로 했습니다"
    return _REMAKE_FIXED_TEXT.get(event_type, "")


#: 생산 파트(공정 칸) 이름 — foms.services.production.part_constants 와 같은 값(이 모듈은 저수준이라 따로 둔다).
_PRODUCTION_PART_KR = {"cut": "재단", "edge": "엣지", "assemble": "조립", "inspect": "검수"}


def _toward(name: str) -> str:
    """이름 + (으)로 — 받침이 없거나 ㄹ 받침이면 '로'."""
    last = name[-1:] or " "
    if "가" <= last <= "힣":
        final = (ord(last) - ord("가")) % 28
        return f"{name}로" if final in (0, 8) else f"{name}으로"
    return f"{name}으로"


def _object(name: str) -> str:
    """이름 + 을/를 — 받침이 있으면 '을'(재단을 · 조립을), 없으면 '를'(엣지를 · 검수를)."""
    last = name[-1:] or " "
    if "가" <= last <= "힣":
        return f"{name}을" if (ord(last) - ord("가")) % 28 else f"{name}를"
    return f"{name}을"


def _describe_part_claim(event_type: str, payload: dict[str, Any]) -> str:
    """파트 카드 3판에 새로 생긴 기록만 글로(설계서 2026-11-23 §4-11) — 담당 바꾸기 · 시작 취소 · 같이 작업 · 반장의 남의 시작
    취소(2026-11-25 multi-holder §8-1 · §8-2 26) · 공정 칸 손 체크.

    지금 있던 기록(작업 시작 · 기본 · 완료 · 되돌리기 · 옛 공정 칸 체크)은 빈 글을 돌려 지금 글 그대로 둔다.
    """
    if event_type == "PRODUCTION_PART_MARKED":
        part = _PRODUCTION_PART_KR.get(str(payload.get("part") or ""), "")
        action = payload.get("action")
        if action == "takeover":
            before = str(payload.get("from_name") or "").strip() or "다른 사람"
            after = str(payload.get("by_name") or "").strip()
            return f"{part} 담당을 {before}에서 {_toward(after)} 바꿨습니다" if after else f"{part} 담당을 바꿨습니다"
        if action == "release":
            holder = str(payload.get("holder_name") or "").strip()
            return f"{part} 작업 시작을 취소했습니다" + (f" ({holder})" if holder else "")
        if action == "join":
            return f"{_object(part)} 같이 작업하기 시작했습니다" if part else "같이 작업하기 시작했습니다"
        if action == "remove":
            target = str(payload.get("target_name") or "").strip() or "다른 사람"
            return f"{part} {target}의 작업 시작을 취소했습니다"
        return ""
    if event_type == "PRODUCTION_STEP_CHECKED" and payload.get("via") == "sheet":
        # 'sheet' = 사람이 공정 칸을 손으로 바꿈(작업 시트 · '내 공정' [끝] · PC [고치기] 모두 같은 공정 API) — 자리 말은 쓰지 않는다
        part = _PRODUCTION_PART_KR.get(str(payload.get("key") or ""), "")
        return f"{part} 칸을 손으로 " + ("작업 완료 처리했습니다" if payload.get("done") else "작업 취소했습니다")
    return ""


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
