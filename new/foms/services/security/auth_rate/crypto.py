"""몸은 foms/core/login/lock_crypto.py 에 있다. 여기에는 옛 이름만 남긴다."""
# ruff: noqa: F401
from foms.core.login.lock_crypto import (
    AuthRateCryptoError,
    ENV_MASTER,
    PACKET_ID,
    PAYLOAD_ALG,
    PAYLOAD_VERSION,
    _AAD_PREFIX,
    _KEY_BYTES,
    _NONCE_BYTES,
    _aad,
    _b64url,
    _b64url_decode,
    decrypt_key_material,
    demo,
    encrypt_key_material,
    fingerprint,
    new_key_material,
    resolve_master_key,
    sha256_hex,
)

if __name__ == "__main__":  # pragma: no cover
    demo()
