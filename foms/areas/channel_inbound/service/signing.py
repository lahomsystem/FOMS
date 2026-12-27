"""웹훅 서명과 토큰을 견준다."""

from __future__ import annotations

import hashlib
import hmac

from foms.core.settings import env_text

#: 웹훅을 만들 때 채널톡이 준 열쇠. 브랜드마다 채널이 따로라 열쇠도 따로 받는다.
CHANNEL_SIGNING_KEY = env_text("CHANNEL_SIGNING_KEY")
CHANNEL_SIGNING_KEY_HAUD = env_text("CHANNEL_SIGNING_KEY_HAUD")
CHANNEL_SIGNING_KEY_LAHOM = env_text("CHANNEL_SIGNING_KEY_LAHOM")


def signing_keys() -> list[str]:
    """채워 둔 웹훅 열쇠만 준다. 하나도 없으면 빈 목록이다."""
    return [key for key in (CHANNEL_SIGNING_KEY, CHANNEL_SIGNING_KEY_HAUD, CHANNEL_SIGNING_KEY_LAHOM) if key]


def verify_channel_signature(raw_body: bytes, signature: str) -> bool:
    """받은 본문의 서명이 열쇠 가운데 하나와 맞는지 본다."""
    if not signature:
        return False
    for key in signing_keys():
        expected_hash = hmac.new(
            key.encode("utf-8"),
            msg=raw_body,
            digestmod=hashlib.sha256,
        ).hexdigest()
        if hmac.compare_digest(expected_hash, signature):
            return True
    return False


def verify_channel_webhook_token(token: str) -> bool:
    """주소 끝의 ``?token=`` 값이 열쇠 가운데 하나와 같은지 본다. 채널톡이 준 토큰이 곧 서명 열쇠다."""
    if not token:
        return False
    return any(hmac.compare_digest(key, token) for key in signing_keys())
