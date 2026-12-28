"""보내기 전 임시본의 상태를 바꾸는 규칙."""

from __future__ import annotations

import datetime
from typing import Optional

from sqlalchemy.orm import Session

from foms.services.datetime_kst import now_utc_naive
from models import DRAWING_WIZARD_PENDING_TTL_SECONDS, DrawingWizardPending

#: 지금 상태에서 넘어갈 수 있는 다음 상태. DELETED 는 끝이라 갈 곳이 없다.
_TRANSITIONS: dict[str, frozenset[str]] = {
    "READY": frozenset({"CLAIMED", "DELETE_PENDING", "QUARANTINED"}),
    "CLAIMED": frozenset({"DELETE_PENDING", "DELETED", "QUARANTINED"}),
    "DELETE_PENDING": frozenset({"DELETED"}),
    "QUARANTINED": frozenset({"DELETE_PENDING"}),
    "DELETED": frozenset(),
}


class DrawingWizardPendingError(ValueError):
    """임시본을 다룰 수 없을 때 나는 오류. 파일 자리가 틀렸거나 상태를 바꿀 수 없을 때다."""


class PendingStateError(DrawingWizardPendingError):
    """지금 상태에서 넘어갈 수 없는 상태로 바꾸려 했다."""


class PendingConcurrencyError(DrawingWizardPendingError):
    """읽은 뒤에 다른 사람이 먼저 상태를 바꿨다."""


def _exports_prefix(order_id: int) -> str:
    """그 주문의 임시본 그림을 두는 저장소 폴더. 끝에 ``/`` 가 붙는다."""
    return f"orders/{order_id}/drawing_wizard/exports/"


def _validate_object_key(order_id: int, object_key: str) -> None:
    """파일 자리가 그 주문의 임시본 폴더 안인지 본다. 아니면 오류를 낸다."""
    key = (object_key or "").strip()
    if not key or key.startswith("/") or ".." in key:
        raise DrawingWizardPendingError("pending object_key 가 올바르지 않습니다.")
    if not key.startswith(_exports_prefix(order_id)):
        raise DrawingWizardPendingError("pending object_key 경로가 올바르지 않습니다.")


def record_pending(
    session: Session,
    *,
    order_id: int,
    object_key: str,
    owner_user_id: Optional[int] = None,
    now: Optional[datetime.datetime] = None,
    ttl_seconds: int = DRAWING_WIZARD_PENDING_TTL_SECONDS,
) -> DrawingWizardPending:
    """저장소에 올린 시트 그림을 임시본 한 줄(READY)로 적는다.

    Args:
        session: 쓰고 있는 세션. 커밋은 부르는 쪽이 한다.
        order_id: 주문 번호.
        object_key: 그림의 저장소 자리. 그 주문의 임시본 폴더 안이어야 한다.
        owner_user_id: 그림을 올린 사람 번호. 모르면 None 이다.
        now: 만든 때. 없으면 지금이다.
        ttl_seconds: 쓰이지 않은 임시본을 치우기까지의 초. 기본은 7일이다.

    Returns:
        번호를 받은 임시본 한 줄.

    Raises:
        DrawingWizardPendingError: 파일 자리가 그 주문의 임시본 폴더가 아니다.
    """
    _validate_object_key(order_id, object_key)
    now = now or now_utc_naive()
    pending = DrawingWizardPending(
        order_id=order_id,
        owner_user_id=owner_user_id,
        object_key=object_key.strip(),
        state="READY",
        row_version=1,
        created_at=now,
        expires_at=now + datetime.timedelta(seconds=ttl_seconds),
    )
    session.add(pending)
    session.flush()
    return pending


def transition(
    session: Session,
    pending: DrawingWizardPending,
    to_state: str,
    *,
    expected_row_version: Optional[int] = None,
    now: Optional[datetime.datetime] = None,
) -> DrawingWizardPending:
    """임시본의 상태를 ``to_state`` 로 바꾸고 저장 번호를 1 올린다.

    Args:
        session: 쓰고 있는 세션. 커밋은 부르는 쪽이 한다.
        pending: 바꿀 임시본. ``get_pending(for_update=True)`` 로 잠가 둔 것이 좋다.
        to_state: 바꿀 상태(:data:`models.DRAWING_WIZARD_PENDING_STATES` 가운데 하나).
        expected_row_version: 주면 지금 저장 번호와 같아야 한다. 다르면 다른 사람이 먼저 바꾼 것이다.
        now: 쓰지 않는다.

    Returns:
        상태를 바꾼 임시본.

    Raises:
        PendingStateError: 지금 상태에서는 ``to_state`` 로 바꿀 수 없다.
        PendingConcurrencyError: 저장 번호가 다르다.
    """
    del now  # 바꾼 때를 적을 칸이 표에 없다
    allowed = _TRANSITIONS.get(pending.state, frozenset())
    if to_state not in allowed:
        raise PendingStateError(
            f"pending {pending.id}: {pending.state} → {to_state} 전이는 허용되지 않습니다.")
    if expected_row_version is not None and pending.row_version != expected_row_version:
        raise PendingConcurrencyError(
            f"pending {pending.id} row_version 불일치"
            f"(expected {expected_row_version}, actual {pending.row_version}).")
    pending.state = to_state
    pending.row_version = (pending.row_version or 0) + 1
    session.flush()
    return pending


def mark_delete_pending(session: Session, pending: DrawingWizardPending,
                        *, expected_row_version: Optional[int] = None) -> DrawingWizardPending:
    """임시본을 지울 것으로 표시한다. 파일 삭제 예약과 한 번에 저장해야 한다."""
    return transition(session, pending, "DELETE_PENDING",
                      expected_row_version=expected_row_version)


def mark_deleted(session: Session, pending: DrawingWizardPending,
                 *, expected_row_version: Optional[int] = None) -> DrawingWizardPending:
    """파일이 지워진 것을 확인한 뒤 임시본을 지운 것으로 표시한다."""
    return transition(session, pending, "DELETED", expected_row_version=expected_row_version)
