"""요청 한도 이름을 서명하는 열쇠의 상태를 바꾼다. 열쇠를 처음 켤 때와 새 열쇠로 갈 때 운영 도구가 부른다.

상태는 한 줄뿐인 표에 있고 이 차례로만 넘어간다.

``EMPTY`` → ``READY`` → ``ACTIVE`` → ``ROTATION_READY`` → ``ROTATING`` → ``ACTIVE``

열쇠를 갈 때는 ``ROTATING`` 동안 옛 열쇠도 함께 받다가, 정한 시간이 지나면 옛 열쇠를 버린다.
여기서는 커밋하지 않는다. 승인을 확인하는 일과 상태를 바꾸는 일이 한 거래로 묶여야 해서 부르는 쪽이 커밋한다.
"""

from __future__ import annotations

import json
from datetime import timedelta
from typing import Any

from sqlalchemy.orm import Query, Session

from foms.core.time_kst import now_utc_naive
from models import AuthRateKeyState

__all__ = [
    "MODES",
    "PACKET_ID",
    "SCOPE_TARGET",
    "AuthRateStateError",
    "bootstrap_activate",
    "bootstrap_prepare",
    "build_scope",
    "load_singleton_for_update",
    "read_state",
    "rotation_activate",
    "rotation_finalize",
    "rotation_prepare",
]

PACKET_ID = "AUTH-ACCOUNT-01"

#: 승인서에 적는 대상. 표에 줄이 하나뿐이라 늘 같다.
SCOPE_TARGET = "AUTH_RATE_KEY_STATE"
MODES = ("EMPTY", "READY", "ACTIVE", "ROTATION_READY", "ROTATING")


class AuthRateStateError(RuntimeError):
    """지금 상태에서는 할 수 없는 일이다. 이 예외가 나면 아무것도 바뀌지 않았다."""


def build_scope(
    operation_id: str, phase: str, artifact_sha256: str, expected_version: int, expected_generation: int
) -> dict[str, Any]:
    """승인서에 적을 내용. 승인할 때와 실행할 때 이 내용이 똑같아야 하므로 칸을 더하거나 빼지 않는다."""
    return {
        "schema_version": 1,
        "operation_id": operation_id,
        "packet_id": PACKET_ID,
        "target_ids_or_family": SCOPE_TARGET,
        "phase": phase,
        "artifact_sha256": artifact_sha256,
        "expected_version": expected_version,
        "expected_generation": expected_generation,
    }


def _the_row(session: Session) -> Query[AuthRateKeyState]:
    return session.query(AuthRateKeyState).filter(AuthRateKeyState.id == 1)


def _found(row: AuthRateKeyState | None) -> AuthRateKeyState:
    if row is None:
        raise AuthRateStateError("auth_rate_key_state singleton (id=1) is missing (unseeded).")
    return row


def load_singleton_for_update(session: Session) -> AuthRateKeyState:
    """상태 줄을 잠그고 읽는다. 줄이 없으면 :class:`AuthRateStateError`."""
    return _found(_the_row(session).with_for_update().one_or_none())


def read_state(session: Session) -> AuthRateKeyState:
    """상태 줄을 잠그지 않고 읽는다. 승인서에 적을 번호를 볼 때 쓴다."""
    return _found(_the_row(session).one_or_none())


def _lock_row_in(session: Session, expected_version: int, mode: str, refusal: str) -> AuthRateKeyState:
    """상태 줄을 잠근 뒤, 승인받을 때 본 것 그대로인지 확인한다."""
    row = load_singleton_for_update(session)
    if row.version != expected_version:
        raise AuthRateStateError(
            f"state version {row.version} != expected {expected_version} (concurrent change)."
        )
    if row.mode != mode:
        raise AuthRateStateError(f"{refusal} (got {row.mode}).")
    return row


def _stage_pending(row: AuthRateKeyState, key_id: str, ciphertext: str, artifact_sha256: str, now: Any) -> None:
    """새 열쇠를 대기 칸에 넣는다. 암호로 싼 값인지, 이름이 맞는지 먼저 본다. 열쇠 원문이 DB 에 들어가면 안 된다."""
    if not key_id:
        raise AuthRateStateError("pending_key_id must be non-empty.")
    try:
        envelope = json.loads(ciphertext)
    except (ValueError, TypeError) as exc:
        raise AuthRateStateError("pending_key_ciphertext must be a JSON envelope.") from exc
    if not isinstance(envelope, dict) or envelope.get("key_id") != key_id:
        raise AuthRateStateError("pending_key_ciphertext envelope key_id must match pending_key_id.")
    row.pending_key_id = key_id
    row.pending_key_ciphertext = ciphertext
    row.prepared_key_artifact_sha256 = artifact_sha256
    row.prepared_at = now


def _promote_pending(row: AuthRateKeyState, now: Any) -> None:
    """대기 칸의 열쇠를 쓰는 칸으로 옮긴다."""
    row.active_key_id = row.pending_key_id
    row.active_key_ciphertext = row.pending_key_ciphertext
    row.pending_key_id = None
    row.pending_key_ciphertext = None
    row.activated_at = now


def _finish(session: Session, row: AuthRateKeyState, operation_id: str, now: Any, admin_user_id: int | None) -> bytes:
    """바뀐 때와 사람을 적고 번호를 올린다. 승인 기록에 해시로 남길 결과를 답한다. 열쇠 값은 넣지 않는다."""
    row.version = (row.version or 1) + 1
    row.updated_at = now
    row.updated_by_admin_user_id = admin_user_id
    session.flush()
    result = {
        "operation": operation_id,
        "mode": row.mode,
        "version": row.version,
        "generation": row.generation,
        "active_key_id": row.active_key_id,
        "previous_key_id": row.previous_key_id,
        "pending_key_id": row.pending_key_id,
    }
    return json.dumps(result, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def bootstrap_prepare(
    session: Session,
    *,
    pending_key_id: str,
    pending_key_ciphertext: str,
    prepared_key_artifact_sha256: str,
    expected_version: int,
    updated_by_admin_user_id: int | None,
    now: Any | None = None,
) -> bytes:
    """``EMPTY`` → ``READY``. 첫 열쇠를 대기 칸에 넣는다. 아직 쓰지 않는다."""
    now = now or now_utc_naive()
    row = _lock_row_in(session, expected_version, "EMPTY", "bootstrap prepare requires mode EMPTY")
    _stage_pending(row, pending_key_id, pending_key_ciphertext, prepared_key_artifact_sha256, now)
    row.mode = "READY"
    row.generation = 1
    return _finish(session, row, "AUTH_RATE_BOOTSTRAP_PREPARE", now, updated_by_admin_user_id)


def bootstrap_activate(
    session: Session,
    *,
    prepared_rollout_artifact_sha256: str,
    expected_version: int,
    updated_by_admin_user_id: int | None,
    now: Any | None = None,
) -> bytes:
    """``READY`` → ``ACTIVE``. 첫 열쇠를 쓰기 시작한다."""
    now = now or now_utc_naive()
    row = _lock_row_in(session, expected_version, "READY", "bootstrap activate requires mode READY")
    if not row.pending_key_id or not row.pending_key_ciphertext:
        raise AuthRateStateError("READY state has no pending key to activate.")
    _promote_pending(row, now)
    row.mode = "ACTIVE"
    row.prepared_rollout_artifact_sha256 = prepared_rollout_artifact_sha256
    return _finish(session, row, "AUTH_RATE_BOOTSTRAP_ACTIVATE", now, updated_by_admin_user_id)


def rotation_prepare(
    session: Session,
    *,
    pending_key_id: str,
    pending_key_ciphertext: str,
    prepared_key_artifact_sha256: str,
    expected_version: int,
    updated_by_admin_user_id: int | None,
    now: Any | None = None,
) -> bytes:
    """``ACTIVE`` → ``ROTATION_READY``. 다음 열쇠를 대기 칸에 넣는다. 세대는 새 열쇠를 넣을 때마다 오른다."""
    now = now or now_utc_naive()
    row = _lock_row_in(session, expected_version, "ACTIVE", "rotation prepare requires mode ACTIVE")
    if row.previous_key_id is not None or row.pending_key_id is not None:
        raise AuthRateStateError("rotation prepare requires empty previous/pending key slots.")
    _stage_pending(row, pending_key_id, pending_key_ciphertext, prepared_key_artifact_sha256, now)
    row.mode = "ROTATION_READY"
    row.generation = (row.generation or 0) + 1
    return _finish(session, row, "AUTH_RATE_ROTATION_PREPARE", now, updated_by_admin_user_id)


def rotation_activate(
    session: Session,
    *,
    grace_seconds: int,
    prepared_rollout_artifact_sha256: str,
    expected_version: int,
    updated_by_admin_user_id: int | None,
    now: Any | None = None,
) -> bytes:
    """``ROTATION_READY`` → ``ROTATING``. 새 열쇠를 쓰고, 옛 열쇠도 ``grace_seconds`` 초 동안 받는다."""
    now = now or now_utc_naive()
    if grace_seconds < 0:
        raise AuthRateStateError("grace_seconds must be non-negative.")
    row = _lock_row_in(session, expected_version, "ROTATION_READY", "rotation activate requires ROTATION_READY")
    if not row.pending_key_id or not row.active_key_id:
        raise AuthRateStateError("rotation activate requires both active and pending keys.")
    row.previous_key_id = row.active_key_id
    row.previous_key_ciphertext = row.active_key_ciphertext
    _promote_pending(row, now)
    row.previous_not_after = now + timedelta(seconds=int(grace_seconds))
    row.mode = "ROTATING"
    row.prepared_rollout_artifact_sha256 = prepared_rollout_artifact_sha256
    return _finish(session, row, "AUTH_RATE_ROTATION_ACTIVATE", now, updated_by_admin_user_id)


def rotation_finalize(
    session: Session,
    *,
    prepared_rollout_artifact_sha256: str,
    expected_version: int,
    updated_by_admin_user_id: int | None,
    now: Any | None = None,
) -> bytes:
    """``ROTATING`` → ``ACTIVE``. 함께 받기로 한 시간이 지난 뒤에만 옛 열쇠를 버린다."""
    now = now or now_utc_naive()
    row = _lock_row_in(session, expected_version, "ROTATING", "rotation finalize requires mode ROTATING")
    if row.previous_not_after is None or row.previous_not_after > now:
        raise AuthRateStateError("rotation finalize requires the previous deadline to have passed.")
    row.previous_key_id = None
    row.previous_key_ciphertext = None
    row.previous_not_after = None
    row.mode = "ACTIVE"
    row.prepared_rollout_artifact_sha256 = prepared_rollout_artifact_sha256
    return _finish(session, row, "AUTH_RATE_ROTATION_FINALIZE", now, updated_by_admin_user_id)
