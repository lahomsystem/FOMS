"""도면 마법사 임시본의 규칙."""

from __future__ import annotations

import datetime
from typing import Optional

from sqlalchemy.orm import Session

from foms.services.datetime_kst import now_utc_naive
from models import DRAWING_WIZARD_PENDING_TTL_SECONDS, DrawingWizardPending

#: 허용 state 전이 그래프(§2.6 line 530). DELETED 는 terminal(빈 집합).
_TRANSITIONS: dict[str, frozenset[str]] = {
    "READY": frozenset({"CLAIMED", "DELETE_PENDING", "QUARANTINED"}),
    "CLAIMED": frozenset({"DELETE_PENDING", "DELETED", "QUARANTINED"}),
    "DELETE_PENDING": frozenset({"DELETED"}),
    "QUARANTINED": frozenset({"DELETE_PENDING"}),
    "DELETED": frozenset(),
}


class DrawingWizardPendingError(ValueError):
    """WIZ pending 계약 위반(부재 pending, 잘못된 key, 불법 전이, 낙관적 충돌)."""


class PendingStateError(DrawingWizardPendingError):
    """허용되지 않은 state 전이 시도."""


class PendingConcurrencyError(DrawingWizardPendingError):
    """``expected_row_version`` 불일치(다른 트랜잭션이 먼저 전이함)."""


def _exports_prefix(order_id: int) -> str:
    """해당 주문의 server-derived export pending 접두사(끝에 ``/``)."""
    return f"orders/{order_id}/drawing_wizard/exports/"


def _validate_object_key(order_id: int, object_key: str) -> None:
    """object_key 가 해당 주문의 server-derived exports 경로인지 검증(traversal 거부)."""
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
    """export 된 sheet PNG 를 READY pending child row 로 기록한다(server-derived key).

    Args:
        session: business transaction 세션(호출자 소유·commit 미수행).
        order_id: 대상 주문 id.
        object_key: server-derived export key(``orders/<id>/drawing_wizard/exports/`` 접두).
        owner_user_id: export 를 소유한 도면 담당자 id(감사용, None 허용).
        now: 기준 시각(테스트 주입). 기본 :func:`now_utc_naive`.
        ttl_seconds: orphan cleanup 지평(초). 기본 7일.

    Returns:
        flush 된 READY :class:`~models.DrawingWizardPending`.

    Raises:
        DrawingWizardPendingError: object_key 가 server-derived exports 경로가 아님.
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
    """pending 을 ``to_state`` 로 전이한다(state machine + optimistic row_version bump).

    Args:
        session: business transaction 세션(호출자 소유).
        pending: 전이 대상 행(호출자가 ``get_pending(for_update=True)`` 로 잠그길 권장).
        to_state: 목표 state(:data:`models.DRAWING_WIZARD_PENDING_STATES` 중 하나).
        expected_row_version: 주면 현재 ``row_version`` 과 일치해야 한다(낙관적 잠금).
        now: 기준 시각(미사용 시각 주입 여지·현재는 예약).

    Returns:
        전이된(``row_version`` bump) pending.

    Raises:
        PendingStateError: 현재 state 에서 ``to_state`` 로의 전이가 허용되지 않음.
        PendingConcurrencyError: ``expected_row_version`` 불일치.
    """
    del now  # 시각 기록은 현재 컬럼 없음(예약 인자); 전이는 row_version 만 bump.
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
    """pending 을 DELETE_PENDING 으로 전이한다(WIZ-DELETE-01 이 STORAGE_DELETE enqueue 와 동 tx)."""
    return transition(session, pending, "DELETE_PENDING",
                      expected_row_version=expected_row_version)


def mark_deleted(session: Session, pending: DrawingWizardPending,
                 *, expected_row_version: Optional[int] = None) -> DrawingWizardPending:
    """DELETE_PENDING pending 을 worker 삭제 확인 후 DELETED terminal 로 전이한다."""
    return transition(session, pending, "DELETED", expected_row_version=expected_row_version)
