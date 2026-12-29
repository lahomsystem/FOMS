"""쉬는 날 신청 줄을 읽는다."""

from __future__ import annotations

from typing import Optional

from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from models import InstallerDayoffRequest, User

#: 목록 하나가 싣는 가장 많은 신청 수.
_LIST_LIMIT = 200
_NEWEST_FIRST = (InstallerDayoffRequest.created_at.desc(), InstallerDayoffRequest.id.desc())


def requests_of_worker(
    db: Session, worker_name: str, user_id: Optional[int], statuses: tuple[str, ...]
) -> list[InstallerDayoffRequest]:
    """이름이나 계정이 같은 신청 가운데 상태가 ``statuses`` 인 것."""
    cond = InstallerDayoffRequest.worker_name == worker_name
    if user_id is not None:
        cond = or_(cond, InstallerDayoffRequest.user_id == user_id)
    return (
        db.query(InstallerDayoffRequest)
        .filter(InstallerDayoffRequest.status.in_(statuses), cond)
        .all()
    )


def recent_requests_of_user(db: Session, user_id: int) -> list[InstallerDayoffRequest]:
    """이 계정이 낸 신청(새것부터 200건)."""
    return (
        db.query(InstallerDayoffRequest)
        .filter(InstallerDayoffRequest.user_id == user_id)
        .order_by(*_NEWEST_FIRST)
        .limit(_LIST_LIMIT)
        .all()
    )


def recent_requests(db: Session, status: Optional[str]) -> list[InstallerDayoffRequest]:
    """모든 사람의 신청(받아 주거나 취소한 때까지 쳐서 마지막으로 바뀐 것부터 200건). ``status`` 가 None 이면 상태를 가리지 않는다."""
    query = db.query(InstallerDayoffRequest)
    if status is not None:
        query = query.filter(InstallerDayoffRequest.status == status)
    last_change = func.coalesce(InstallerDayoffRequest.decided_at, InstallerDayoffRequest.created_at)
    return query.order_by(last_change.desc(), InstallerDayoffRequest.id.desc()).limit(_LIST_LIMIT).all()


def count_requests(db: Session, status: str) -> int:
    """이 상태인 신청 수."""
    return db.query(InstallerDayoffRequest).filter(InstallerDayoffRequest.status == status).count()


def lock_user(db: Session, user_id: int) -> None:
    """사람 줄을 잠근다. 같은 사람이 두 창에서 함께 신청해도 날짜 검사가 겹치지 않는다."""
    db.query(User).filter(User.id == user_id).with_for_update().one_or_none()


def locked_request(db: Session, request_id: int) -> Optional[InstallerDayoffRequest]:
    """신청 한 줄을 잠그고 읽는다. 없으면 None 이다."""
    return (
        db.query(InstallerDayoffRequest)
        .filter(InstallerDayoffRequest.id == request_id)
        .with_for_update()
        .one_or_none()
    )


def locked_requests(db: Session, status: str) -> list[InstallerDayoffRequest]:
    """이 상태인 신청을 모두 잠그고 번호 차례로 읽는다."""
    return (
        db.query(InstallerDayoffRequest)
        .filter(InstallerDayoffRequest.status == status)
        .order_by(InstallerDayoffRequest.id)
        .with_for_update()
        .all()
    )
