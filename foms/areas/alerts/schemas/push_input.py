"""휴대폰이 보낸 알림 받기 값을 다듬는다."""

from __future__ import annotations

import datetime as dt_mod
import hashlib
from typing import Any, Optional, Tuple
from urllib.parse import urlparse

from models import NotificationPushSubscription

MAX_ENDPOINT_LENGTH = 2048


def endpoint_hash(endpoint: str) -> str:
    """push endpoint 원문의 sha256 hex(로그/감사용, 원문 유출 방지)."""
    return hashlib.sha256(endpoint.encode("utf-8")).hexdigest()


def _clip(value: Any, length: int) -> Optional[str]:
    """DB 컬럼 길이에 맞춰 문자열을 자른다(None 은 그대로)."""
    if value is None:
        return None
    return str(value)[:length]


def validate_endpoint(endpoint: Any) -> Tuple[Optional[str], Optional[str]]:
    """endpoint 문자열 검증. ``(정상값, 오류사유)`` 튜플을 반환한다.

    https URL 이면서 2048자 이내여야 한다.
    """
    if not endpoint or not isinstance(endpoint, str):
        return None, "endpoint_required"
    endpoint = endpoint.strip()
    if len(endpoint) > MAX_ENDPOINT_LENGTH:
        return None, "endpoint_too_long"
    parsed = urlparse(endpoint)
    if parsed.scheme != "https" or not parsed.netloc:
        return None, "endpoint_must_be_https"
    return endpoint, None


def apply_subscription_fields(
    sub: NotificationPushSubscription, keys: dict, data: dict, now: dt_mod.datetime
) -> None:
    """구독 row 에 keys/메타/타임스탬프를 반영(revoked 해제 포함)."""
    sub.p256dh = keys.get("p256dh")
    sub.auth = keys.get("auth")
    sub.platform = _clip(data.get("platform"), 30)
    sub.browser = _clip(data.get("browser"), 50)
    sub.device_label = _clip(data.get("device_label"), 100)
    sub.permission_state = _clip(data.get("permission_state"), 20)
    sub.last_seen_at = now
    sub.revoked_at = None


def read_event(data: dict) -> tuple[int, str, str | None]:
    """휴대폰이 알려 온 (알림 번호, ``opened`` 나 ``closed``, 오류 이름). 오류 이름이 있으면 앞의 둘은 쓰지 않는다."""
    try:
        notification_id = int(data.get("notification_id"))
    except (TypeError, ValueError):
        return 0, "", "invalid_notification_id"
    event = (data.get("event") or "").strip().lower()
    return notification_id, event, None if event in ("opened", "closed") else "invalid_event"
