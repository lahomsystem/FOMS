"""웹훅 서명과 토큰을 견준다."""

from __future__ import annotations

import hashlib
import hmac
import os

CHANNEL_SIGNING_KEY = os.environ.get("CHANNEL_SIGNING_KEY", "")

#: 브랜드 채널별 웹훅 서명 키(라홈·하우드는 채널톡 채널이 따로라 웹훅 키도 따로다).
#: 기존 ``CHANNEL_SIGNING_KEY`` 웹훅을 그대로 두고 새 웹훅을 더 만들 수 있게 따로 받는다.
CHANNEL_SIGNING_KEY_HAUD = os.environ.get("CHANNEL_SIGNING_KEY_HAUD", "")
CHANNEL_SIGNING_KEY_LAHOM = os.environ.get("CHANNEL_SIGNING_KEY_LAHOM", "")


def verify_channel_signature(raw_body: bytes, signature: str) -> bool:
    """Validate the inbound ChannelTalk webhook signature.

    라홈·하우드는 채널톡 채널이 따로라 웹훅도 채널마다 하나씩이고 서명 키가 다르다
    (설계서 2026-10-20). 기본 키 ``CHANNEL_SIGNING_KEY`` 와 채널별 키
    ``CHANNEL_SIGNING_KEY_HAUD``·``CHANNEL_SIGNING_KEY_LAHOM`` 중 하나라도 맞으면 통과한다.
    """
    if not signature:
        return False
    keys = [key for key in (CHANNEL_SIGNING_KEY, CHANNEL_SIGNING_KEY_HAUD,
                            CHANNEL_SIGNING_KEY_LAHOM) if key]
    for key in keys:
        expected_hash = hmac.new(
            key.encode("utf-8"),
            msg=raw_body,
            digestmod=hashlib.sha256,
        ).hexdigest()
        if hmac.compare_digest(expected_hash, signature):
            return True
    return False


def verify_channel_webhook_token(token: str) -> bool:
    """채널 설정 웹훅의 ``?token=`` 값을 브랜드 채널별 키와 상수 시간 비교한다.

    서명 키와 같은 env(``CHANNEL_SIGNING_KEY``·``_HAUD``·``_LAHOM``)를 쓴다 — 웹훅을 만들 때
    채널톡이 주는 토큰이 곧 이 값이다.
    """
    if not token:
        return False
    keys = [key for key in (CHANNEL_SIGNING_KEY, CHANNEL_SIGNING_KEY_HAUD,
                            CHANNEL_SIGNING_KEY_LAHOM) if key]
    return any(hmac.compare_digest(key, token) for key in keys)
