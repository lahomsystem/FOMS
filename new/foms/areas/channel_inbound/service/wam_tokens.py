"""작은 창 토큰과 짧은 링크 토큰을 푼다."""

from __future__ import annotations

import logging
from typing import Any

from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from foms.services.security.signing.signing_keys import resolve_legacy_secret, resolve_secret_key_list

logger = logging.getLogger("foms.services.channel_security")
WAM_DEFAULT_SCOPES = ("page", "attachments")
WAM_DEFAULT_ALLOWED_SECTIONS = ("customer", "site", "schedule", "people", "items", "attachments")

#: 토큰 종류마다 다른 서명 이름. 바꾸면 이미 나간 링크가 모두 열리지 않는다.
_WAM_LABELS = {
    "launch": "wam-launch-token",
    "entry": "wam-entry-token",
    "shortlink": "wam-short-link",
    "session": "wam-session-token",
}


def _wam_serializer(kind: str) -> URLSafeTimedSerializer:
    """토큰 종류에 맞는 서명 도구. 서명 열쇠가 바뀌었을 수 있어 부를 때마다 새로 만든다."""
    label = _WAM_LABELS[kind]
    keys = resolve_secret_key_list("wam", label, legacy_secret=resolve_legacy_secret())
    return URLSafeTimedSerializer(keys, salt=label)


def _normalize_wam_payload(payload: Any) -> dict[str, Any] | None:
    """토큰에 든 값을 늘 같은 모양으로 채운다. 주문 번호가 없거나 숫자가 아니면 None 이다."""
    if not isinstance(payload, dict):
        return None

    normalized = dict(payload)
    order_id = _whole_number(normalized.get("order_id"))
    if order_id is None:
        return None

    normalized["order_id"] = order_id
    scopes = _texts(normalized.get("scopes"), WAM_DEFAULT_SCOPES)
    normalized["scopes"] = scopes
    normalized["allowed_sections"] = _texts(normalized.get("allowed_sections"), WAM_DEFAULT_ALLOWED_SECTIONS)
    attachment_scope = normalized.get("attachment_scope") or ("order" if "attachments" in scopes else "none")
    normalized["attachment_scope"] = str(attachment_scope)
    normalized["mapped_foms_user_id"] = _whole_number(normalized.get("mapped_foms_user_id"))
    normalized["nonce"] = str(normalized["nonce"]) if normalized.get("nonce") else None
    normalized.setdefault("token_type", "wam_launch")
    normalized.setdefault("source", "launch_token")
    return normalized


def _whole_number(value: Any) -> int | None:
    """숫자로 바꾼다. 비었거나 숫자가 아니면 None 이다."""
    if value in (None, ""):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _texts(value: Any, default: tuple[str, ...]) -> list[str]:
    """글자 하나든 여럿이든 목록으로 만든다. 비었으면 ``default`` 다."""
    if not value:
        return list(default)
    if isinstance(value, str):
        return [value]
    return [str(item) for item in value if item]


def verify_wam_short_link_token(token: str, max_age: int = 30 * 24 * 3600) -> dict[str, Any] | None:
    """짧은 링크의 토큰을 풀어 주문 번호와 볼 수 있는 자리를 준다. 틀렸거나 ``max_age`` 초가 지났으면 None 이다."""
    try:
        payload = _wam_serializer("shortlink").loads(token, max_age=max_age)
        if isinstance(payload, int):
            payload = {
                "manager_id": "wam_viewer",
                "order_id": payload,
                "token_type": "wam_shortlink",
                "source": "short_link",
            }
        if isinstance(payload, str) and payload.isdigit():
            payload = {
                "manager_id": "wam_viewer",
                "order_id": int(payload),
                "token_type": "wam_shortlink",
                "source": "short_link",
            }
        if isinstance(payload, dict) and "o" in payload:
            payload = {
                "manager_id": payload.get("m", "wam_viewer"),
                "order_id": payload.get("o"),
                "token_type": "wam_shortlink",
                "source": "short_link",
                "scopes": payload.get("s"),
                "allowed_sections": payload.get("a"),
                "attachment_scope": payload.get("t"),
                "mapped_foms_user_id": payload.get("u"),
            }

        normalized = _normalize_wam_payload(payload)
        if normalized:
            return normalized

        logger.warning("[ChannelSecurity] Invalid WAM short link payload type")
        return None
    except SignatureExpired:
        logger.warning("[ChannelSecurity] WAM short link expired")
        return None
    except BadSignature:
        logger.warning("[ChannelSecurity] Invalid WAM short link token")
        return None
