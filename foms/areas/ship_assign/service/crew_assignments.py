"""주문에 붙인 시공 작업자 기록."""

from __future__ import annotations

import datetime
from typing import List, Optional, Sequence

from sqlalchemy.orm import Session

from foms.areas.ship_assign.queries import crew
from foms.services.datetime_kst import now_utc_naive
from models import Order, OrderInstallationAssignment

MAX_INSTALLATION_WORKERS = 20
REASON_MAX = 500


class CrewError(RuntimeError):
    """작업자를 붙이고 떼지 못한 까닭의 바탕. ``status_code`` 가 답의 상태 번호가 된다."""

    status_code = 409
    error_code = "CREW_ERROR"


class CrewValidationError(CrewError):
    """받은 값이 틀렸다(빈 칸 · 너무 긴 글). 422 다."""

    status_code = 422
    error_code = "CREW_VALIDATION"


class AssignmentCapExceededError(CrewError):
    """한 주문에 붙은 작업자가 20명을 넘는다. 409 다."""

    status_code = 409
    error_code = "INSTALLATION_ASSIGNMENT_CAP"

    def __init__(self, order_id: int, requested: int):
        super().__init__(
            f"order {order_id} would have {requested} active installation workers "
            f"(max {MAX_INSTALLATION_WORKERS})."
        )
        self.order_id = order_id
        self.requested = requested


class InactiveWorkerError(CrewValidationError):
    """쉬고 있는 작업자를 새로 붙이려 한다. 422 다."""

    error_code = "INSTALLATION_WORKER_INACTIVE"

    def __init__(self, worker_id: int):
        super().__init__(f"installation worker {worker_id} is inactive or missing.")
        self.worker_id = worker_id


def _lock_order(session: Session, order_id: int) -> Order:
    """주문 줄을 잠근다. 두 요청이 동시에 와도 사람 수와 겹침을 바르게 센다. 주문이 없으면 오류다."""
    order = crew.lock_order(session, order_id)
    if order is None:
        raise CrewValidationError(f"order {order_id} not found.")
    return order


def _assert_active_worker(session: Session, worker_id: int) -> None:
    """새로 붙일 작업자가 있고 쉬는 중이 아닌지 본다."""
    worker = crew.find_worker(session, worker_id)
    if worker is None or not worker.is_active:
        raise InactiveWorkerError(worker_id)


def _clean_reason(reason: Optional[str]) -> Optional[str]:
    """떼는 까닭을 다듬는다. 비었으면 None 이고 500자를 넘으면 거절한다."""
    trimmed = (reason or "").strip()
    if not trimmed:
        return None
    if len(trimmed) > REASON_MAX:
        raise CrewValidationError(f"reason exceeds {REASON_MAX} chars.")
    return trimmed


def replace_workers(
    session: Session, *, order_id: int, worker_ids: Sequence[int],
    reason: Optional[str] = None, actor_user_id: Optional[int] = None,
    now: Optional[datetime.datetime] = None,
) -> List[OrderInstallationAssignment]:
    """주문에 붙은 작업자를 ``worker_ids`` 와 같게 맞춘다.

    빠진 사람은 떼고 새 사람은 붙인다. 그대로인 사람은 건드리지 않아 붙인 때가 남는다. 20명을
    넘거나 같은 번호가 겹치거나 쉬는 사람이 있으면 거절한다.

    Returns:
        맞춘 뒤 붙어 있는 줄. 붙인 차례다.
    """
    ts = now or now_utc_naive()
    ids = [int(w) for w in worker_ids]
    if len(set(ids)) != len(ids):
        raise CrewValidationError("duplicate worker_id in replace set.")
    if len(ids) > MAX_INSTALLATION_WORKERS:
        raise AssignmentCapExceededError(order_id, len(ids))
    clean = _clean_reason(reason)
    _lock_order(session, order_id)
    for wid in ids:
        _assert_active_worker(session, wid)
    current = {r.worker_id: r for r in crew.active_assignments(session, order_id)}
    target = set(ids)
    for wid, row in current.items():
        if wid not in target:
            row.status = 'RELEASED'
            row.released_at = ts
            row.released_by_user_id = actor_user_id
            row.release_reason = clean or "REPLACED"
    for wid in ids:
        if wid not in current:
            session.add(OrderInstallationAssignment(
                order_id=order_id, worker_id=wid, status='ACTIVE',
                assigned_at=ts, assigned_by_user_id=actor_user_id,
            ))
    session.flush()
    return crew.active_assignments(session, order_id)


def active_worker_ids(session: Session, order_id: int) -> List[int]:
    """주문에 지금 붙어 있는 작업자 번호. 번호 차례다."""
    return sorted(crew.active_assigned_worker_ids(session, order_id))


__all__ = [
    "MAX_INSTALLATION_WORKERS", "REASON_MAX",
    "CrewError", "CrewValidationError", "AssignmentCapExceededError", "InactiveWorkerError",
    "replace_workers", "active_worker_ids",
]
