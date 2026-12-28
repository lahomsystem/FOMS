"""받은 웹훅 원문을 암호 봉투에 넣고 꺼낸다."""

from __future__ import annotations

import base64
import hashlib
import json
import os
from typing import Any

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from foms.core.settings import env_text
from foms.services.security.backfill.crypto import lp

WEBHOOK_SOURCE = "channeltalk"
WEBHOOK_DEDUP_DAYS = 30
_WEBHOOK_ENVELOPE_KEY_ENV = "CHANNEL_WEBHOOK_ENVELOPE_KEY"
_WEBHOOK_ENVELOPE_VERSION = 1
_WEBHOOK_ENVELOPE_ALG = "AES-256-GCM"
_WEBHOOK_ENVELOPE_AAD_PREFIX = b"FOMS_CHANNEL_WEBHOOK_ENVELOPE_V1\0"
_WEBHOOK_ENVELOPE_MIN_KEY_BYTES = 32  # AES-256
_WEBHOOK_ENVELOPE_NONCE_BYTES = 12


def _b64url(raw: bytes) -> str:
    """끝의 = 를 뗀 base64url 글자로 바꾼다."""
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64url_decode(text_value: str) -> bytes:
    """끝의 = 를 뗀 base64url 글자를 되돌린다."""
    pad = "=" * (-len(text_value) % 4)
    return base64.urlsafe_b64decode(text_value + pad)


def webhook_canonical_bytes(payload: Any) -> bytes:
    """칸의 차례나 빈칸이 달라도 내용이 같으면 늘 같은 글자가 나오게 적는다."""
    return json.dumps(
        payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")


def webhook_content_hash(payload: Any) -> str:
    """내용의 지문. 같은 글이 또 왔는지 가리고, 봉투를 이 글에 묶는 데 쓴다."""
    return hashlib.sha256(webhook_canonical_bytes(payload)).hexdigest()


def webhook_envelope_key() -> bytes:
    """봉투를 잠그는 열쇠를 읽는다.

    Raises:
        RuntimeError: 열쇠가 없거나 16진수가 아니거나 32바이트보다 짧을 때.
    """
    raw = env_text(_WEBHOOK_ENVELOPE_KEY_ENV)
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
    """봉투를 보낸 곳과 글의 지문에 묶는 값. 다른 글의 봉투와 바꿔치기하면 풀리지 않는다."""
    return _WEBHOOK_ENVELOPE_AAD_PREFIX + lp(source, content_hash)


def encrypt_webhook_payload(raw_body: bytes, *, content_hash: str, source: str) -> dict:
    """받은 본문을 암호 봉투에 넣는다. 읽을 수 있는 원문은 어디에도 남기지 않는다.

    Raises:
        RuntimeError: 봉투 열쇠를 쓸 수 없을 때.
    """
    key = webhook_envelope_key()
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
    """암호 봉투를 풀어 받은 본문을 돌려준다.

    Raises:
        RuntimeError: 봉투의 모양이 다르거나, 다른 글의 봉투이거나, 고친 흔적이 있을 때.
    """
    if not isinstance(envelope, dict):
        raise RuntimeError("webhook envelope must be a JSON object")
    if (envelope.get("version") != _WEBHOOK_ENVELOPE_VERSION
            or envelope.get("alg") != _WEBHOOK_ENVELOPE_ALG):
        raise RuntimeError("unsupported webhook envelope version/alg")
    key = webhook_envelope_key()
    aad = _webhook_envelope_aad(source, content_hash)
    if hashlib.sha256(aad).hexdigest() != envelope.get("aad_sha256"):
        raise RuntimeError("webhook envelope AAD mismatch")
    nonce = _b64url_decode(envelope["nonce_b64url"])
    ciphertext = _b64url_decode(envelope["ciphertext_b64url"])
    try:
        return AESGCM(key).decrypt(nonce, ciphertext, aad)
    except InvalidTag as exc:
        raise RuntimeError("webhook envelope authentication failed") from exc
