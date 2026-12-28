"""못 보낸 알림톡 목록의 한 줄을 만든다."""

from __future__ import annotations

from typing import Any

from foms.areas.alimtalk.schemas.failures import _IN_FLIGHT, _MEASURE_FAILED, _RETRYING_STATUSES, _SHARE_TYPES, _payload
from foms.services.datetime_kst import format_datetime_kst
from models import Order, OrderEvent, User

# 사유 코드 → 사람 문구. 화면 3곳(erp-alimtalk-send.js·tablet-measure-form.js·erp-share.js)
# 의 맵과 미러 관계다 — 문구를 고칠 땐 네 곳을 같이 본다.
_REASON_LABELS = {
    "order_not_found": "주문을 찾을 수 없습니다",
    "partner_order": "협력사 주문 — 고객 연락은 협력사가 합니다",
    "not_configured": "알림톡 서버 설정이 없습니다",
    "not_eligible": "실측 일정이 확정되지 않았습니다",
    "no_valid_phone": "고객 휴대폰 번호가 올바르지 않습니다",
    "brand_profile_missing": "이 발주사의 알림톡 발신프로필이 아직 등록되지 않았습니다",
    "auth": "알림톡 인증 정보가 올바르지 않습니다",
    "balance": "알림톡 잔액이 부족합니다",
    "template_mismatch": "승인된 템플릿과 본문이 일치하지 않습니다",
    "invalid_phone": "수신 번호가 올바르지 않습니다",
    "length_exceeded": "본문이 1,000자를 넘었습니다",
    "network": "전송 중 네트워크 오류가 발생했습니다",
    "unknown": "알 수 없는 오류입니다",
}

# 안내 종류 표기. 공유는 payload.kind 가 무엇을 보냈는지 말한다.
_SHARE_KIND_LABELS = {
    "drawing": "도면 공유",
    "estimate": "계약서 공유",
    "bundle": "도면+계약서 공유",
}


def _is_failure(event: OrderEvent) -> bool:
    """이 이벤트가 '손님에게 못 갔다'를 뜻하는가.

    진행 중 선점 표식은 제외한다 — 이걸 빼먹으면 정상 발송 건이 실패로 보인다.

    Args:
        event: 판정할 이벤트.

    Returns:
        실패로 세어야 하면 True.
    """
    payload = _payload(event)
    if event.event_type == _MEASURE_FAILED:
        error = payload.get("error")
        return bool(error) and error != _IN_FLIGHT
    if event.event_type in _SHARE_TYPES:
        return payload.get("status") == "failed"
    return False


def _kind_label(event: OrderEvent) -> str:
    """무슨 안내였는지 사람 말로.

    Args:
        event: 대상 이벤트.

    Returns:
        표시 문구.
    """
    if event.event_type == _MEASURE_FAILED:
        return "실측 예약 안내"
    kind = str(_payload(event).get("kind") or "")
    base = _SHARE_KIND_LABELS.get(kind, "공유 링크")
    return f"{base} (문자)" if event.event_type == "SHARE_SMS" else base


def _reason_label(event: OrderEvent) -> str:
    """실패 사유를 사람 말로. 모르는 코드는 코드 그대로 보여준다(숨기지 않는다).

    Args:
        event: 대상 이벤트.

    Returns:
        사유 문구.
    """
    code = str(_payload(event).get("error") or "").strip()
    if not code:
        return "사유가 기록되지 않았습니다"
    return _REASON_LABELS.get(code, code)


def _source_label(event: OrderEvent) -> str:
    """자동으로 나간 것인지 사람이 누른 것인지.

    Args:
        event: 대상 이벤트.

    Returns:
        ``'자동'`` 또는 ``'수동'``.
    """
    if event.event_type in _SHARE_TYPES:
        return "수동"
    payload = _payload(event)
    if payload.get("manual") or event.created_by_user_id:
        return "수동"
    return "자동"


def _retry_state(event: OrderEvent, outbox_by_key: dict[str, str]) -> str:
    """지금도 다시 시도하는 중인지, 더는 안 나가는지.

    공유 발송은 요청 스레드 동기라 재시도가 없다 — 언제나 최종이다.

    Args:
        event: 대상 이벤트.
        outbox_by_key: 멱등키 → outbox 상태 map.

    Returns:
        ``'다시 시도 중'`` 또는 ``'최종 실패'``.
    """
    if event.event_type in _SHARE_TYPES:
        return "최종 실패"
    key = str(_payload(event).get("dedupe_key") or "")
    status = outbox_by_key.get(key)
    return "다시 시도 중" if status in _RETRYING_STATUSES else "최종 실패"


def _customer_phone(order: Order | None) -> str:
    """받는 번호. 가리지 않는다(관리자 전용 화면 — 사용자 지시).

    Args:
        order: 대상 주문(없을 수 있다 — 감사 원장은 주문보다 오래 산다).

    Returns:
        전화번호 문자열(없으면 ``'-'``).
    """
    if order is None:
        return "-"
    structured = order.structured_data if isinstance(order.structured_data, dict) else {}
    parties = structured.get("parties") if isinstance(structured.get("parties"), dict) else {}
    customer = parties.get("customer") if isinstance(parties.get("customer"), dict) else {}
    return str(customer.get("phone") or order.phone or "-").strip() or "-"


def _row(
    event: OrderEvent,
    orders: dict[int, Order],
    outbox_by_key: dict[str, str],
    user_map: dict[int, User],
) -> dict[str, Any]:
    """화면이 그대로 그릴 한 줄.

    Args:
        event: 대상 이벤트.
        orders: 배치 조회한 주문 map.
        outbox_by_key: 멱등키 → outbox 상태 map.
        user_map: 행위자 id → User map.

    Returns:
        템플릿용 dict.
    """
    order = orders.get(int(event.order_id)) if event.order_id else None
    actor = user_map.get(event.created_by_user_id) if event.created_by_user_id else None
    return {
        "event_id": int(event.id),
        "when": format_datetime_kst(event.created_at, "%Y-%m-%d %H:%M") or "-",
        "kind": _kind_label(event),
        "order_id": int(event.order_id) if event.order_id else None,
        "customer_name": (order.customer_name if order is not None else None) or "(삭제된 주문)",
        "phone": _customer_phone(order),
        "reason": _reason_label(event),
        "source": _source_label(event),
        "state": _retry_state(event, outbox_by_key),
        "actor": (actor.name or actor.username) if actor is not None else "",
    }
