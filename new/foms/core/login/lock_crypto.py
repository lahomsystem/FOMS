"""요청 한도 이름을 서명하는 열쇠를 암호로 싸고 푼다.

싸는 데 쓰는 큰 열쇠는 환경 값 ``FOMS_AUTH_RATE_MASTER_KEY_B64URL`` 에서만 온다. 다른 곳에서 쓰는 DPAPI 는
싼 그 Windows 한 대에서만 풀려서, 서버 여러 대가 함께 풀어야 하는 이 열쇠에는 쓸 수 없다.

싼 값은 열쇠의 지문(``key_id``)에 묶는다. 열쇠를 갈면서 칸이 바뀌어도 그대로 풀리고, 남의 싼 값을 이 지문인 척
넣으면 풀리지 않는다. 열쇠 원문은 DB · 파일 · 로그 · 명령줄 어디에도 남기지 않는다.
"""

from __future__ import annotations

import base64
import hashlib
import os

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from foms.services.security.backfill.crypto import lp

ENV_MASTER = "FOMS_AUTH_RATE_MASTER_KEY_B64URL"
PAYLOAD_VERSION = 1
PAYLOAD_ALG = "AES-256-GCM"
PACKET_ID = "AUTH-ACCOUNT-01"
_KEY_BYTES = 32
_NONCE_BYTES = 12
_AAD_PREFIX = b"FOMS_AUTH_RATE_KEY_V1\0"


class AuthRateCryptoError(RuntimeError):
    """큰 열쇠가 없거나, 싼 값이 맞지 않아 풀 수 없다."""


def _b64url(raw: bytes) -> str:
    """끝의 ``=`` 을 뗀 base64url 글."""
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64url_decode(text: str) -> bytes:
    pad = "=" * (-len(text) % 4)
    return base64.urlsafe_b64decode(text + pad)


def sha256_hex(data: bytes) -> str:
    """SHA-256 을 16진수 글로."""
    return hashlib.sha256(data).hexdigest()


def resolve_master_key(*, master_b64url: str | None = None) -> bytes:
    """큰 열쇠를 읽는다. 없거나 길이가 틀리면 :class:`AuthRateCryptoError`. 대신 쓸 값을 코드에 두지 않는다."""
    raw = master_b64url if master_b64url is not None else os.environ.get(ENV_MASTER)
    raw = (raw or "").strip()
    if not raw:
        raise AuthRateCryptoError(
            f"{ENV_MASTER} is not set; auth-rate key material cannot be decrypted "
            "(fail-closed; no hardcoded master fallback)."
        )
    try:
        key = _b64url_decode(raw)
    except (ValueError, TypeError) as exc:
        raise AuthRateCryptoError(f"{ENV_MASTER} is not valid base64url.") from exc
    if len(key) != _KEY_BYTES:
        raise AuthRateCryptoError(f"{ENV_MASTER} must decode to {_KEY_BYTES} bytes (got {len(key)}).")
    return key


def new_key_material() -> bytes:
    """새 열쇠. 받은 쪽은 곧바로 싸야 하고, 저장하거나 로그에 적으면 안 된다."""
    return os.urandom(_KEY_BYTES)


def fingerprint(material: bytes) -> str:
    """열쇠의 지문. ``key_id`` 로 쓴다. 지문에서 열쇠를 되짚을 수 없어 DB 와 로그에 적어도 된다."""
    return sha256_hex(material)


def _aad(key_id: str) -> bytes:
    return _AAD_PREFIX + lp(PACKET_ID, key_id)


def encrypt_key_material(material: bytes, master: bytes, *, key_id: str) -> dict:
    """열쇠를 싼다. ``key_id`` 는 그 열쇠의 지문이어야 한다. 아니면 :class:`AuthRateCryptoError`."""
    if len(master) != _KEY_BYTES:
        raise AuthRateCryptoError("master key must be 32 bytes (AES-256).")
    if fingerprint(material) != key_id:
        raise AuthRateCryptoError("key_id must equal the fingerprint of the material.")
    aad = _aad(key_id)
    nonce = os.urandom(_NONCE_BYTES)
    ciphertext = AESGCM(master).encrypt(nonce, material, aad)
    return {
        "version": PAYLOAD_VERSION,
        "alg": PAYLOAD_ALG,
        "key_id": key_id,
        "nonce_b64url": _b64url(nonce),
        "aad_sha256": sha256_hex(aad),
        "ciphertext_b64url": _b64url(ciphertext),
    }


def decrypt_key_material(envelope: dict, master: bytes, *, key_id: str) -> bytes:
    """싼 값을 풀어 열쇠를 준다. 지문이 다르거나 누가 손댄 값이면 :class:`AuthRateCryptoError`."""
    if not isinstance(envelope, dict):
        raise AuthRateCryptoError("payload envelope must be a JSON object.")
    if envelope.get("version") != PAYLOAD_VERSION or envelope.get("alg") != PAYLOAD_ALG:
        raise AuthRateCryptoError("unsupported payload envelope version/alg.")
    if envelope.get("key_id") != key_id:
        raise AuthRateCryptoError("envelope key_id does not match the requested key_id.")
    aad = _aad(key_id)
    if sha256_hex(aad) != envelope.get("aad_sha256"):
        raise AuthRateCryptoError("payload AAD mismatch (key_id drift).")
    nonce = _b64url_decode(envelope["nonce_b64url"])
    ciphertext = _b64url_decode(envelope["ciphertext_b64url"])
    try:
        material = AESGCM(master).decrypt(nonce, ciphertext, aad)
    except InvalidTag as exc:
        raise AuthRateCryptoError(
            "AES-GCM authentication failed (tampered ciphertext/nonce or wrong master)."
        ) from exc
    if fingerprint(material) != key_id:
        raise AuthRateCryptoError("decrypted material fingerprint does not match key_id.")
    return material


def demo() -> None:
    """싸고 풀기, 손댄 값 막기, 지문 속이기 막기를 한 번씩 해 본다. 운영에 넣기 전에 손으로 돌리는 점검이다."""
    master = os.urandom(_KEY_BYTES)
    mat = new_key_material()
    kid = fingerprint(mat)
    env = encrypt_key_material(mat, master, key_id=kid)
    assert decrypt_key_material(env, master, key_id=kid) == mat
    bad = dict(env)
    ct = _b64url_decode(bad["ciphertext_b64url"])
    bad["ciphertext_b64url"] = _b64url(bytes([ct[0] ^ 1]) + ct[1:])
    try:
        decrypt_key_material(bad, master, key_id=kid)
        raise AssertionError("tampered ciphertext must fail")
    except AuthRateCryptoError:
        pass
    try:
        decrypt_key_material(env, master, key_id="0" * 64)
        raise AssertionError("key_id spoof must fail")
    except AuthRateCryptoError:
        pass
    print("auth_rate.crypto demo OK")
