"""올리기 표를 끝낼 때 읽고 잠그는 줄."""

from __future__ import annotations

from sqlalchemy.orm import Session

from models import Order, OrderAttachment, OrderItemIdentity, UploadTicket

__all__ = ["attachment_of_key", "lock_item", "lock_order", "lock_ticket"]


def lock_ticket(session: Session, ticket_id: int) -> UploadTicket | None:
    """올리기 표를 잠가 돌려준다. 같은 표를 동시에 두 번 끝내지 못하게 한다."""
    return session.query(UploadTicket).filter(UploadTicket.id == ticket_id).with_for_update().one_or_none()


def attachment_of_key(session: Session, object_key: str) -> OrderAttachment | None:
    """그 저장 열쇠로 가장 먼저 만든 첨부를 돌려준다."""
    return (
        session.query(OrderAttachment)
        .filter(OrderAttachment.storage_key == object_key)
        .order_by(OrderAttachment.id)
        .first()
    )


def lock_order(session: Session, order_id: int) -> Order | None:
    """주문 줄을 잠가 돌려준다."""
    return session.query(Order).filter(Order.id == order_id).with_for_update().one_or_none()


def lock_item(session: Session, item_id: str) -> OrderItemIdentity | None:
    """품목 줄을 잠가 돌려준다. 첨부로 굳히는 사이에 그 품목이 빠지지 못하게 한다."""
    return session.query(OrderItemIdentity).filter(OrderItemIdentity.id == item_id).with_for_update().one_or_none()
