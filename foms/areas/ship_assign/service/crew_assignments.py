"""주문에 붙인 시공 작업자 기록."""

from __future__ import annotations

import datetime
from dataclasses import dataclass
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

from sqlalchemy.orm import Session

from foms.areas.ship_assign.queries import crew
from foms.areas.ship_assign.service.crew_workers import CrewError, CrewValidationError
from foms.services.datetime_kst import now_utc_naive
from models import Order, OrderInstallationAssignment

MAX_INSTALLATION_WORKERS = 20
MIN_INSTALLATION_WORKERS = 0
REASON_MAX = 500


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


class WorkerAlreadyAssignedError(CrewError):
    """이미 붙어 있는 작업자를 같은 주문에 또 붙이려 한다. 409 다."""

    status_code = 409
    error_code = "WORKER_ALREADY_ASSIGNED"

    def __init__(self, order_id: int, worker_id: int):
        super().__init__(
            f"worker {worker_id} is already actively assigned to order {order_id}."
        )
        self.order_id = order_id
        self.worker_id = worker_id


class AssignmentNotActiveError(CrewError):
    """떼려는 작업자가 주문에 붙어 있지 않다. 409 다."""

    status_code = 409
    error_code = "INSTALLATION_ASSIGNMENT_NOT_ACTIVE"

    def __init__(self, order_id: int, worker_id: int):
        super().__init__(
            f"no active installation assignment for order {order_id}, worker {worker_id}."
        )
        self.order_id = order_id
        self.worker_id = worker_id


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


def _clean_reason(reason: Optional[str], *, required: bool) -> Optional[str]:
    """떼는 까닭을 다듬는다. ``required`` 면 1~500자여야 한다."""
    trimmed = (reason or "").strip()
    if not trimmed:
        if required:
            raise CrewValidationError("reason is required (1..500 chars).")
        return None
    if len(trimmed) > REASON_MAX:
        raise CrewValidationError(f"reason exceeds {REASON_MAX} chars.")
    return trimmed


def assign_worker(
    session: Session, *, order_id: int, worker_id: int,
    actor_user_id: Optional[int] = None, now: Optional[datetime.datetime] = None,
) -> OrderInstallationAssignment:
    """작업자 한 사람을 주문에 붙인다. 커밋은 부르는 쪽이 한다.

    이미 붙어 있거나 20명을 넘으면 409, 없거나 쉬고 있는 작업자면 422 다.
    """
    ts = now or now_utc_naive()
    _lock_order(session, order_id)
    _assert_active_worker(session, worker_id)
    active = crew.active_assignments(session, order_id)
    if any(r.worker_id == worker_id for r in active):
        raise WorkerAlreadyAssignedError(order_id, worker_id)
    if len(active) + 1 > MAX_INSTALLATION_WORKERS:
        raise AssignmentCapExceededError(order_id, len(active) + 1)
    row = OrderInstallationAssignment(
        order_id=order_id, worker_id=worker_id, status='ACTIVE',
        assigned_at=ts, assigned_by_user_id=actor_user_id,
    )
    session.add(row)
    session.flush()
    return row


def release_worker(
    session: Session, *, order_id: int, worker_id: int, reason: str,
    actor_user_id: Optional[int] = None, now: Optional[datetime.datetime] = None,
) -> OrderInstallationAssignment:
    """붙어 있는 작업자를 뗀다. 지우지 않고 뗀 때와 까닭을 적어 이력으로 남긴다.

    붙어 있지 않으면 409 다. 까닭은 1~500자를 꼭 적어야 한다.
    """
    ts = now or now_utc_naive()
    clean = _clean_reason(reason, required=True)
    _lock_order(session, order_id)
    row = crew.active_assignment(session, order_id, worker_id)
    if row is None:
        raise AssignmentNotActiveError(order_id, worker_id)
    row.status = 'RELEASED'
    row.released_at = ts
    row.released_by_user_id = actor_user_id
    row.release_reason = clean
    session.flush()
    return row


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
    clean = _clean_reason(reason, required=False)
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


def assignment_history(session: Session, order_id: int) -> List[dict]:
    """주문에 붙었던 작업자 이력. 뗀 것도 담고 붙인 차례로 준다."""
    return [
        {
            "id": r.id,
            "worker_id": r.worker_id,
            "status": r.status,
            "assigned_at": r.assigned_at,
            "assigned_by_user_id": r.assigned_by_user_id,
            "released_at": r.released_at,
            "released_by_user_id": r.released_by_user_id,
            "release_reason": r.release_reason,
        }
        for r in crew.all_assignments(session, order_id)
    ]


def _normalize_name(name) -> str:
    """이름을 견주기 좋게 다듬는다. 출고 화면과 같이 앞뒤 공백을 빼고 소문자로 바꾼다."""
    return str(name or "").strip().lower()


@dataclass(frozen=True)
class FreeNameAudit:
    """주문에 글자로만 적힌 이름을 명부와 견준 결과.

    Attributes:
        matched: ``다듬은 이름 -> 작업자 번호``.
        unmatched: 명부에 없는 이름. 사람이 명부에 올려야 한다.
        occurrences: ``다듬은 이름 -> [주문 번호, ...]``.
    """

    matched: Dict[str, int]
    unmatched: List[str]
    occurrences: Dict[str, List[int]]


def _worker_id_by_name(session: Session) -> Dict[str, int]:
    """명부에 있는 사람의 다듬은 이름 → 번호. 같은 이름이 여럿이면 먼저 읽은 사람이다."""
    out: Dict[str, int] = {}
    for worker in crew.active_workers(session):
        key = _normalize_name(worker.display_name)
        if key:
            out.setdefault(key, worker.id)
    return out


def _written_names(order: Order) -> List[str]:
    """주문의 시공자 칸에 적힌 이름을 다듬어 겹치지 않게 준다. 모양이 틀리면 빈 목록이다."""
    sd = order.structured_data
    if not isinstance(sd, dict):
        return []
    workers = (sd.get('shipment') or {}).get('construction_workers') or []
    if not isinstance(workers, (list, tuple)):
        return []
    return list(dict.fromkeys(key for key in map(_normalize_name, workers) if key))


def audit_free_names(session: Session) -> FreeNameAudit:
    """주문에 글자로만 적힌 시공자 이름을 명부와 견준다. 읽기만 하고 명부에 새로 올리지 않는다."""
    name_to_worker = _worker_id_by_name(session)
    occurrences: Dict[str, List[int]] = {}
    for order in crew.orders_with_document(session):
        for name in _written_names(order):
            occurrences.setdefault(name, []).append(order.id)

    matched = {k: name_to_worker[k] for k in occurrences if k in name_to_worker}
    unmatched = sorted(k for k in occurrences if k not in name_to_worker)
    return FreeNameAudit(matched=matched, unmatched=unmatched, occurrences=occurrences)


def apply_backfill(
    session: Session, pairs: Iterable[Tuple[int, int]], *,
    actor_user_id: Optional[int] = None, now: Optional[datetime.datetime] = None,
) -> int:
    """사람이 확인한 ``(주문 번호, 작업자 번호)`` 대로 붙인다.

    이름으로는 붙이지 않는다. 이미 붙어 있는 것은 건너뛰므로 다시 돌려도 된다.

    Returns:
        새로 붙인 수.
    """
    created = 0
    for order_id, worker_id in pairs:
        if worker_id in active_worker_ids(session, order_id):
            continue  # 이미 붙어 있으면 건너뛴다.
        assign_worker(
            session, order_id=order_id, worker_id=worker_id,
            actor_user_id=actor_user_id, now=now,
        )
        created += 1
    return created


__all__ = [
    "MAX_INSTALLATION_WORKERS", "MIN_INSTALLATION_WORKERS", "REASON_MAX",
    "AssignmentCapExceededError", "WorkerAlreadyAssignedError",
    "AssignmentNotActiveError", "InactiveWorkerError",
    "assign_worker", "release_worker", "replace_workers",
    "active_worker_ids", "assignment_history",
    "FreeNameAudit", "audit_free_names", "apply_backfill",
]
