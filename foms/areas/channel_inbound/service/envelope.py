"""받은 웹훅 원문을 암호 봉투에 넣고 꺼낸다."""

from __future__ import annotations

import base64
import hashlib
import json
import os
from typing import Any

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from foms.services.security.backfill.crypto import lp

WEBHOOK_SOURCE = "channeltalk"
WEBHOOK_DEDUP_DAYS = 30
_WEBHOOK_ENVELOPE_KEY_ENV = "CHANNEL_WEBHOOK_ENVELOPE_KEY"
_WEBHOOK_ENVELOPE_VERSION = 1
_WEBHOOK_ENVELOPE_ALG = "AES-256-GCM"
_WEBHOOK_ENVELOPE_AAD_PREFIX = b"FOMS_CHANNEL_WEBHOOK_ENVELOPE_V1\0"
_WEBHOOK_ENVELOPE_MIN_KEY_BYTES = 32  # AES-256
_WEBHOOK_ENVELOPE_NONCE_BYTES = 12  # GCM standard nonce


def _b64url(raw: bytes) -> str:
    """padding 없는 base64url 인코딩."""
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64url_decode(text_value: str) -> bytes:
    """padding 없는 base64url 을 raw bytes 로 decode."""
    pad = "=" * (-len(text_value) % 4)
    return base64.urlsafe_b64decode(text_value + pad)


def webhook_canonical_bytes(payload: Any) -> bytes:
    """payload 의 JCS-style canonical JSON bytes(dedup·hash 안정화용).

    key 정렬 + 구분자 최소화 + UTF-8 로 결정적 직렬화한다. 서로 다른 key 순서/whitespace
    가 같은 논리 payload 를 다른 hash 로 만들지 않게 한다.

    :param payload: JSON 직렬화 가능한 webhook payload(dict 기대).
    :returns: canonical JSON 의 UTF-8 bytes.

    ponytail: 완전한 RFC 8785(숫자 재정규화)는 아니다. provider payload 는 스키마가
    안정적이라 sort_keys + compact separators 로 충분하다. 숫자 표현이 흔들리면
    canonicaljson 라이브러리로 승급.
    """
    return json.dumps(
        payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")


def webhook_content_hash(payload: Any) -> str:
    """canonical payload 의 sha256 hex(30d dedup key + envelope AAD 바인딩)."""
    return hashlib.sha256(webhook_canonical_bytes(payload)).hexdigest()


def _webhook_envelope_key() -> bytes:
    """Webhook envelope 대칭 key 를 hex-decode 한다(≥32 byte 강제, raw UTF-8 금지).

    :returns: decode 된 32+ byte key.
    :raises RuntimeError: key 미설정·hex 아님·32 byte 미만(fail-closed, 조용한 우회 금지).
    """
    raw = os.environ.get(_WEBHOOK_ENVELOPE_KEY_ENV, "").strip()
    if not raw:
        raise RuntimeError(
            f"{_WEBHOOK_ENVELOPE_KEY_ENV} is required to encrypt webhook payload envelopes"
        )
    try:
        key = bytes.fromhex(raw)
    except ValueError as exc:
        raise RuntimeError(f"{_WEBHOOK_ENVELOPE_KEY_ENV} must be hex-encoded") from exc
    if len(key) < _WEBHOOK_ENVELOPE_MIN_KEY_BYTES:
        raise RuntimeError(
            f"{_WEBHOOK_ENVELOPE_KEY_ENV} must decode to >= {_WEBHOOK_ENVELOPE_MIN_KEY_BYTES} bytes"
        )
    return key


def _webhook_envelope_aad(source: str, content_hash: str) -> bytes:
    """envelope AAD = prefix + LP(source, content_hash) — payload 를 논리 위치에 바인딩."""
    return _WEBHOOK_ENVELOPE_AAD_PREFIX + lp(source, content_hash)


def encrypt_webhook_payload(raw_body: bytes, *, content_hash: str, source: str) -> dict:
    """raw payload 를 AES-256-GCM 으로 암호화해 versioned envelope dict 반환(평문 미저장).

    :param raw_body: webhook 요청 원본 body bytes.
    :param content_hash: JCS canonical hash(AAD 바인딩).
    :param source: provider 식별자(AAD 바인딩).
    :returns: version/alg/nonce/aad_sha256/ciphertext 를 담은 envelope dict.
    :raises RuntimeError: envelope key 미설정/형식 오류(fail-closed).
    """
    key = _webhook_envelope_key()
    aad = _webhook_envelope_aad(source, content_hash)
    nonce = os.urandom(_WEBHOOK_ENVELOPE_NONCE_BYTES)
    ciphertext = AESGCM(key).encrypt(nonce, raw_body, aad)
    return {
        "version": _WEBHOOK_ENVELOPE_VERSION,
        "alg": _WEBHOOK_ENVELOPE_ALG,
        "nonce_b64url": _b64url(nonce),
        "aad_sha256": hashlib.sha256(aad).hexdigest(),
        "ciphertext_b64url": _b64url(ciphertext),
    }


def decrypt_webhook_payload(envelope: dict, *, content_hash: str, source: str) -> bytes:
    """versioned envelope 를 복호화한다(AAD 불일치/GCM 인증 실패는 fail-closed).

    :raises RuntimeError: version/alg mismatch, AAD 불일치, GCM 인증 실패.
    """
    if not isinstance(envelope, dict):
        raise RuntimeError("webhook envelope must be a JSON object")
    if (envelope.get("version") != _WEBHOOK_ENVELOPE_VERSION
            or envelope.get("alg") != _WEBHOOK_ENVELOPE_ALG):
        raise RuntimeError("unsupported webhook envelope version/alg")
    key = _webhook_envelope_key()
    aad = _webhook_envelope_aad(source, content_hash)
    if hashlib.sha256(aad).hexdigest() != envelope.get("aad_sha256"):
        raise RuntimeError("webhook envelope AAD mismatch")
    nonce = _b64url_decode(envelope["nonce_b64url"])
    ciphertext = _b64url_decode(envelope["ciphertext_b64url"])
    try:
        return AESGCM(key).decrypt(nonce, ciphertext, aad)
    except InvalidTag as exc:
        raise RuntimeError("webhook envelope authentication failed") from exc
