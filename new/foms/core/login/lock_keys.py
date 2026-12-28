"""요청을 세는 이름(IP · 계정)을 지금 쓰는 열쇠로 서명한다.

환경 값 ``FOMS_AUTH_RATE_KEY_ENGAGED`` 가 없거나 열쇠를 아직 켜지 않았으면 이름을 그대로 돌려준다.
코드만 올렸는데 세던 이름이 바뀌면 세던 횟수가 모두 0 이 되기 때문이다.

요청 한도는 거드는 장치라서 서명하지 못해도 요청을 막지 않는다. 열쇠 원문은 로그에 남기지 않는다.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
from typing import Any

from foms.core.db import db_session
from foms.core.login.lock_crypto import decrypt_key_material, resolve_master_key
from foms.core.time_kst import now_utc_naive
from models import AuthRateKeyState

logger = logging.getLogger("foms.services.security.auth_rate.key_state")

ENV_ENGAGED = "FOMS_AUTH_RATE_KEY_ENGAGED"

#: 열쇠를 실제로 쓰는 상태. 상태의 흐름은 :mod:`foms.core.login.lock_state` 에 있다.
_LIVE_MODES = ("ACTIVE", "ROTATING")


def _engaged() -> bool:
    return bool((os.environ.get(ENV_ENGAGED) or "").strip())


def _load_row() -> AuthRateKeyState | None:
    """열쇠 상태 한 줄. 열쇠를 갈면 모든 서버가 곧바로 따라야 해서 기억해 두지 않고 요청마다 읽는다."""
    return db_session.query(AuthRateKeyState).filter(AuthRateKeyState.id == 1).one_or_none()


def _decrypt_slot(row: Any, master: bytes, slot: str) -> bytes:
    envelope = json.loads(getattr(row, f"{slot}_key_ciphertext"))
    return decrypt_key_material(envelope, master, key_id=getattr(row, f"{slot}_key_id"))


def accepted_key_material(
    *,
    row: Any = None,
    master: bytes | None = None,
    engaged: bool | None = None,
    now: Any | None = None,
) -> list[bytes]:
    """지금 받는 열쇠들. 첫째가 서명에 쓰는 열쇠다. 열쇠를 가는 동안에는 정한 때까지 옛 열쇠도 함께 준다.

    풀지 못하면 :class:`~foms.core.login.lock_crypto.AuthRateCryptoError`. 비워 둔 값은 환경 값과 DB 에서 읽는다.
    """
    is_engaged = _engaged() if engaged is None else engaged
    if not is_engaged:
        return []
    row = _load_row() if row is None else row
    if row is None or row.mode not in _LIVE_MODES:
        return []
    now = now or now_utc_naive()
    master = resolve_master_key() if master is None else master

    keys: list[bytes] = [_decrypt_slot(row, master, "active")]
    if (
        row.mode == "ROTATING"
        and row.previous_key_id
        and row.previous_key_ciphertext
        and (row.previous_not_after is None or row.previous_not_after > now)
    ):
        keys.append(_decrypt_slot(row, master, "previous"))
    return keys


def active_key_material(
    *,
    row: Any = None,
    master: bytes | None = None,
    engaged: bool | None = None,
    now: Any | None = None,
) -> bytes | None:
    """서명에 쓰는 열쇠. 켜지 않았으면 ``None``."""
    keys = accepted_key_material(row=row, master=master, engaged=engaged, now=now)
    return keys[0] if keys else None


def sign_rate_bucket(
    base_key: str,
    *,
    row: Any = None,
    master: bytes | None = None,
    engaged: bool | None = None,
) -> str:
    """세는 이름을 ``g{세대}:{서명 앞 24자}`` 로 바꾼다. 켜지 않았거나 서명하지 못하면 받은 이름 그대로다.

    켜는 순간 이름이 바뀌어 그때까지 센 횟수는 0 부터 다시 센다. 길어야 하루치라 그대로 둔다.
    """
    is_engaged = _engaged() if engaged is None else engaged
    if not is_engaged:
        return base_key
    try:
        row = _load_row() if row is None else row
        if row is None or row.mode not in _LIVE_MODES:
            return base_key
        material = active_key_material(row=row, master=master, engaged=True)
        if material is None:
            return base_key
        mac = hmac.new(material, base_key.encode("utf-8"), hashlib.sha256).hexdigest()[:24]
        return f"g{row.generation}:{mac}"
    except Exception as exc:  # noqa: BLE001 — 요청마다 지나는 자리라, 서명하지 못했다고 요청까지 실패하면 안 된다
        # failopen: intentional — 서명하지 못하면 이름 그대로 센다. 한도는 계속 걸린다.
        logger.warning("auth-rate bucket signing failed, falling back to unsigned bucket: %s", exc)
        return base_key
