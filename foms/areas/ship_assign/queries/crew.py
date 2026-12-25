"""시공 작업자 명부와 주문 배정을 읽는다."""

from __future__ import annotations

from sqlalchemy.orm import Session

from models import InstallationWorker, Order, OrderInstallationAssignment, User


def find_user(session: Session, user_id: int) -> User | None:
    """사용자 한 사람."""
    return session.query(User).filter(User.id == user_id).one_or_none()


def find_worker(session: Session, worker_id: int) -> InstallationWorker | None:
    """작업자 한 사람. 비활성이어도 준다."""
    return session.get(InstallationWorker, worker_id)


def active_external_id_exists(session: Session, external_worker_id: str) -> bool:
    """이 외부 번호를 쓰는 활성 작업자가 이미 있는가."""
    found = session.query(InstallationWorker.id).filter(
        InstallationWorker.external_worker_id == external_worker_id,
        InstallationWorker.is_active.is_(True),
    )
    return session.query(found.exists()).scalar()


def active_workers(session: Session) -> list[InstallationWorker]:
    """활성 작업자 전부. 차례는 정하지 않는다."""
    return session.query(InstallationWorker).filter(InstallationWorker.is_active.is_(True)).all()


def active_workers_by_name(session: Session) -> list[InstallationWorker]:
    """활성 작업자 전부를 이름 → 번호 차례로."""
    return (
        session.query(InstallationWorker)
        .filter(InstallationWorker.is_active.is_(True))
        .order_by(InstallationWorker.display_name.asc(), InstallationWorker.id.asc())
        .all()
    )


def count_active_assignments(session: Session, worker_id: int) -> int:
    """이 작업자에게 남아 있는 활성 배정 수."""
    return (
        session.query(OrderInstallationAssignment.id)
        .filter(
            OrderInstallationAssignment.worker_id == worker_id,
            OrderInstallationAssignment.status == 'ACTIVE',
        )
        .count()
    )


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


def active_assignment(session: Session, order_id: int, worker_id: int) -> OrderInstallationAssignment | None:
    """주문에 이 작업자를 붙인 활성 배정 하나."""
    return (
        session.query(OrderInstallationAssignment)
        .filter(
            OrderInstallationAssignment.order_id == order_id,
            OrderInstallationAssignment.worker_id == worker_id,
            OrderInstallationAssignment.status == 'ACTIVE',
        )
        .one_or_none()
    )


def active_assigned_worker_ids(session: Session, order_id: int) -> list[int]:
    """주문에 붙은 활성 작업자 번호. 번호 칸만 읽고 차례는 정하지 않는다."""
    rows = session.query(OrderInstallationAssignment.worker_id).filter(
        OrderInstallationAssignment.order_id == order_id,
        OrderInstallationAssignment.status == 'ACTIVE',
    )
    return [worker_id for (worker_id,) in rows]


def all_assignments(session: Session, order_id: int) -> list[OrderInstallationAssignment]:
    """주문의 배정을 뗀 것까지 모두 배정한 차례로."""
    return (
        session.query(OrderInstallationAssignment)
        .filter(OrderInstallationAssignment.order_id == order_id)
        .order_by(OrderInstallationAssignment.assigned_at.asc(), OrderInstallationAssignment.id.asc())
        .all()
    )


def orders_with_document(session: Session) -> list[Order]:
    """주문 문서가 있는 주문 전부."""
    return session.query(Order).filter(Order.structured_data.isnot(None)).all()
