"""명령 주소의 스위치와 서명 열쇠를 읽고 서명을 견준다."""

from __future__ import annotations

import base64
import hashlib
import hmac

from foms.core.settings import env_text

_ENABLED_ENV = "CHANNEL_FUNCTION_ENABLED"
_SIGNING_KEY_ENV = "CHANNEL_FUNCTION_SIGNING_KEY"
_CHANNEL_ID_ENV = "CHANNEL_FUNCTION_CHANNEL_ID"
_MIN_KEY_BYTES = 32


def function_enabled() -> bool:
    """명령을 켜 두었는지. ``CHANNEL_FUNCTION_ENABLED`` 가 ``true`` 일 때만 켜진 것이다."""
    return env_text(_ENABLED_ENV).lower() == "true"


def _decode_signing_key() -> bytes:
    """명령 서명 열쇠를 읽는다.

    Raises:
        RuntimeError: 열쇠가 없거나 16진수가 아니거나 32바이트보다 짧을 때.
    """
    raw = env_text(_SIGNING_KEY_ENV)
    if not raw:
        raise RuntimeError(f"{_SIGNING_KEY_ENV} is required when {_ENABLED_ENV}=true")
    try:
        key = bytes.fromhex(raw)
    except ValueError as exc:
        raise RuntimeError(f"{_SIGNING_KEY_ENV} must be hex-encoded (raw UTF-8 금지)") from exc
    if len(key) < _MIN_KEY_BYTES:
        raise RuntimeError(
            f"{_SIGNING_KEY_ENV} must decode to >= {_MIN_KEY_BYTES} bytes (got {len(key)})"
        )
    return key


def configured_channel_id() -> str:
    """명령을 받아 줄 채널의 번호.

    Raises:
        RuntimeError: 정해 두지 않았을 때.
    """
    channel_id = env_text(_CHANNEL_ID_ENV)
    if not channel_id:
        raise RuntimeError(f"{_CHANNEL_ID_ENV} is required when {_ENABLED_ENV}=true")
    return channel_id


def validate_function_config() -> None:
    """명령을 켜 두었으면 꼭 있어야 하는 열쇠와 채널 번호를 확인한다.

    Raises:
        RuntimeError: 켜 두었는데 하나라도 없거나 틀렸을 때.
    """
    if not function_enabled():
        return
    _decode_signing_key()
    configured_channel_id()


def verify_function_signature(raw_body: bytes, signature: str) -> bool:
    """명령의 서명이 맞는지 본다. 웹훅과는 열쇠도 다르고 서명을 적는 꼴도 다르다(Base64)."""
    if not signature:
        return False
    key = _decode_signing_key()
    digest = hmac.new(key, msg=raw_body, digestmod=hashlib.sha256).digest()
    expected = base64.b64encode(digest).decode("ascii")
    return hmac.compare_digest(expected, signature)
