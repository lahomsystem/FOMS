"""있었던 일 하나를 한 줄 글로 푼다."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from foms.services.erp_policy import STAGE_LABELS, STAGE_NAME_TO_CODE
from foms.services.orders.team_labels import TEAM_LABELS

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
