"""보내기 전 임시본과 빈 도면 정리에 쓸 자료를 DB 에서 읽고, 남길 기록 줄을 더한다."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from models import DrawingWizardPending, Order, OrderAttachment, OrderEvent


def get_pending(
    session: Session, pending_id: int, *, for_update: bool = False
) -> Optional[DrawingWizardPending]:
    """임시본 한 줄. ``for_update`` 면 다른 사람이 못 고치게 잠근다. 없으면 None 이다."""
    query = session.query(DrawingWizardPending).filter(
        DrawingWizardPending.id == pending_id)
    if for_update:
        query = query.with_for_update()
    return query.one_or_none()


def pending_by_key(session: Session, object_key: str) -> Optional[DrawingWizardPending]:
    """저장소 자리가 ``object_key`` 인 임시본 한 줄. 없으면 None 이다."""
    return session.query(DrawingWizardPending).filter_by(object_key=object_key).one_or_none()


def order_attachment(session: Session, order_id: int, attachment_id: int) -> Optional[OrderAttachment]:
    """그 주문에 붙은 첨부 한 줄. 다른 주문의 첨부면 None 이다."""
    return session.query(OrderAttachment).filter(
        OrderAttachment.id == attachment_id,
        OrderAttachment.order_id == order_id,
    ).first()


def add_event(session: Session, **fields: Any) -> OrderEvent:
    """주문 기록 한 줄을 더하고 번호를 받아 돌려준다. 커밋은 부르는 쪽이 한다."""
    event = OrderEvent(**fields)
    session.add(event)
    session.flush()
    return event


def orders_by_id(session: Session, order_ids: Optional[list[int]]) -> Iterable[Order]:
    """주문을 번호 차례로 하나씩 읽는다. ``order_ids`` 가 None 이면 모든 주문이다."""
    stmt = select(Order).order_by(Order.id)
    if order_ids is not None:
        stmt = stmt.where(Order.id.in_(order_ids))
    return session.scalars(stmt)
