"""명령 주소의 스위치와 서명 열쇠를 읽고 서명을 견준다."""

from __future__ import annotations

import base64
import hashlib
import hmac
import os

_ENABLED_ENV = "CHANNEL_FUNCTION_ENABLED"
_SIGNING_KEY_ENV = "CHANNEL_FUNCTION_SIGNING_KEY"
_CHANNEL_ID_ENV = "CHANNEL_FUNCTION_CHANNEL_ID"
_MIN_KEY_BYTES = 32


def function_enabled() -> bool:
    """``CHANNEL_FUNCTION_ENABLED`` 이 명시적으로 ``true`` 일 때만 Function 을 활성화한다.

    기본값은 비활성(provider-first disable gate): 미설정/``false`` 는 blueprint 가 없는
    것처럼 모든 method 를 404 로 닫고 provider 를 호출하지 않는다.

    :returns: Function 이 활성화되어 있으면 True.
    """
    return os.environ.get(_ENABLED_ENV, "false").strip().lower() == "true"


def _decode_signing_key() -> bytes:
    """Function 서명 key 를 hex-decode 한다(≥32 byte 강제, raw UTF-8 금지).

    :returns: decode 된 key bytes.
    :raises RuntimeError: key 미설정·hex 아님·32 byte 미만(loud fail, 조용한 우회 금지).
    """
    raw = os.environ.get(_SIGNING_KEY_ENV, "").strip()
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


def _configured_channel_id() -> str:
    """Function 이 신뢰하는 ChannelTalk channel id(signed context 와 exact 비교 대상).

    :returns: 설정된 channel id.
    :raises RuntimeError: 미설정(fail-start).
    """
    channel_id = os.environ.get(_CHANNEL_ID_ENV, "").strip()
    if not channel_id:
        raise RuntimeError(f"{_CHANNEL_ID_ENV} is required when {_ENABLED_ENV}=true")
    return channel_id


def validate_function_config() -> None:
    """enable 상태의 필수 설정(signing key·channel)을 기동 시 검증한다(fail-start).

    disable 상태(기본)면 no-op — provider-first: 비활성 Function 은 설정을 요구하지 않는다.
    enable 상태에서 key(hex≥32B)·channel 중 하나라도 없으면 ``RuntimeError`` 로 앱 기동을
    막는다. 모듈 import 시 1회 호출되어 잘못 활성화된 배포를 기동 단계에서 차단한다.
    """
    if not function_enabled():
        return
    _decode_signing_key()
    _configured_channel_id()


def verify_function_signature(raw_body: bytes, signature: str) -> bool:
    """Function 요청 서명을 검증한다(Webhook 서명 체계와 완전히 분리).

    hex-decode key → raw body HMAC-SHA256 → Base64 → constant-time 비교. Webhook 이 쓰는
    raw UTF-8 key·hex digest 를 재사용하지 않는다.

    :param raw_body: 요청 원본 body bytes(재직렬화 금지).
    :param signature: ``x-signature`` 헤더의 Base64 서명값.
    :returns: 서명이 유효하면 True, 미서명/위조/형식오류면 False.
    """
    if not signature:
        return False
    key = _decode_signing_key()
    digest = hmac.new(key, msg=raw_body, digestmod=hashlib.sha256).digest()
    expected = base64.b64encode(digest).decode("ascii")
    return hmac.compare_digest(expected, signature)
