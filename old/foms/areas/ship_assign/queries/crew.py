"""시공 작업자 명부와 주문 배정을 읽는다."""

from __future__ import annotations

from sqlalchemy.orm import Session

from models import InstallationWorker, Order, OrderInstallationAssignment


def find_worker(session: Session, worker_id: int) -> InstallationWorker | None:
    """작업자 한 사람. 비활성이어도 준다."""
    return session.get(InstallationWorker, worker_id)


def lock_order(session: Session, order_id: int) -> Order | None:
    """주문 줄을 ``FOR UPDATE`` 로 잠그고 읽는다. 한 주문의 배정을 한 번에 하나씩만 바꾸게 한다."""
    return session.query(Order).filter(Order.id == order_id).with_for_update().one_or_none()


def active_assignments(session: Session, order_id: int) -> list[OrderInstallationAssignment]:
    """주문의 활성 배정을 배정한 차례로."""
    return (
        session.query(OrderInstallationAssignment)
        .filter(
            OrderInstallationAssignment.order_id == order_id,
            OrderInstallationAssignment.status == 'ACTIVE',
        )
        .order_by(OrderInstallationAssignment.assigned_at.asc(), OrderInstallationAssignment.id.asc())
        .all()
    )


def active_assigned_worker_ids(session: Session, order_id: int) -> list[int]:
    """주문에 붙은 활성 작업자 번호. 번호 칸만 읽고 차례는 정하지 않는다."""
    rows = session.query(OrderInstallationAssignment.worker_id).filter(
        OrderInstallationAssignment.order_id == order_id,
        OrderInstallationAssignment.status == 'ACTIVE',
    )
    return [worker_id for (worker_id,) in rows]
