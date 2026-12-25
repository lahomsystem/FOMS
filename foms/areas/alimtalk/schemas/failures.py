"""못 보낸 알림톡을 가리는 값."""

from __future__ import annotations

from typing import Any

from models import OrderEvent

# 실측 예약 안내 이벤트(자동·수동 공통). 실패 축은 payload.error 다.
_MEASURE_FAILED = "ALIMTALK_FAILED"

# 공유 링크 발송 이벤트. 실패 축은 payload.status == 'failed' 다(선점 시 'in_flight').
_SHARE_TYPES = ("SHARE_ALIMTALK", "SHARE_SMS")

# 발송 전 선점 표식 — 실패가 아니라 "진행 중"이다.
_IN_FLIGHT = "in_flight"

# outbox 가 아직 재시도할 수 있는 상태. 그 외(DEAD·DONE·행 없음)는 더 안 나간다.
_RETRYING_STATUSES = frozenset({"PENDING", "PROCESSING"})


def _payload(event: OrderEvent) -> dict[str, Any]:
    """이벤트 payload 를 dict 로 정규화한다(None·비 dict 방어).

    Args:
        event: 대상 이벤트.

    Returns:
        payload dict(없으면 빈 dict).
    """
    payload = event.payload
    return payload if isinstance(payload, dict) else {}
