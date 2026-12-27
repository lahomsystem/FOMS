"""작은 창 토큰과 짧은 링크 토큰을 푼다."""

from __future__ import annotations

import logging
from typing import Any

from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from foms.services.security.signing.signing_keys import resolve_legacy_secret, resolve_secret_key_list

logger = logging.getLogger("foms.services.channel_security")
WAM_DEFAULT_SCOPES = ("page", "attachments")
WAM_DEFAULT_ALLOWED_SECTIONS = ("customer", "site", "schedule", "people", "items", "attachments")

# WAM 토큰 종류 → itsdangerous salt(= HKDF subkey label). 서명 key 는 상태기계에서 파생한다
# (SESSION-SIGNING-SECRET-01). legacy(미engaged/EMPTY/READY)는 legacy raw secret 로 byte-identical.
_WAM_LABELS = {
    "launch": "wam-launch-token",
    "entry": "wam-entry-token",
    "shortlink": "wam-short-link",
    "session": "wam-session-token",
}


def _wam_serializer(kind: str) -> URLSafeTimedSerializer:
    """WAM 토큰 종류별 state-aware 직렬화기(요청마다 상태기계에서 서명 key 파생, process cache 0).

    :param kind: ``launch``/``entry``/``shortlink``/``session``.
    :returns: 현재 서명 상태에 맞는 :class:`URLSafeTimedSerializer`.
    """
    label = _WAM_LABELS[kind]
    keys = resolve_secret_key_list("wam", label, legacy_secret=resolve_legacy_secret())
    return URLSafeTimedSerializer(keys, salt=label)


def _normalize_wam_payload(payload: Any) -> dict[str, Any] | None:
    if not isinstance(payload, dict):
        return None

    normalized = dict(payload)
    order_id = normalized.get("order_id")
    if order_id in (None, ""):
        return None

    try:
        normalized["order_id"] = int(order_id)
    except (TypeError, ValueError):
        return None

    scopes = normalized.get("scopes")
    if not scopes:
        scopes = list(WAM_DEFAULT_SCOPES)
    elif isinstance(scopes, str):
        scopes = [scopes]
    else:
        scopes = [str(scope) for scope in scopes if scope]

    normalized["scopes"] = scopes
    allowed_sections = normalized.get("allowed_sections")
    if not allowed_sections:
        allowed_sections = list(WAM_DEFAULT_ALLOWED_SECTIONS)
    elif isinstance(allowed_sections, str):
        allowed_sections = [allowed_sections]
    else:
        allowed_sections = [str(section) for section in allowed_sections if section]

    normalized["allowed_sections"] = allowed_sections
    attachment_scope = normalized.get("attachment_scope")
    if not attachment_scope:
        attachment_scope = "order" if "attachments" in scopes else "none"
    normalized["attachment_scope"] = str(attachment_scope)

    mapped_user_id = normalized.get("mapped_foms_user_id")
    if mapped_user_id in (None, ""):
        normalized["mapped_foms_user_id"] = None
    else:
        try:
            normalized["mapped_foms_user_id"] = int(mapped_user_id)
        except (TypeError, ValueError):
            normalized["mapped_foms_user_id"] = None

    normalized["nonce"] = str(normalized["nonce"]) if normalized.get("nonce") else None
    normalized.setdefault("token_type", "wam_launch")
    normalized.setdefault("source", "launch_token")
    return normalized


def verify_wam_short_link_token(token: str, max_age: int = 30 * 24 * 3600) -> dict[str, Any] | None:
    """Validate a WAM short-link token and expand compact payload aliases."""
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
