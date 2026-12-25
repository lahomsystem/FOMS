"""도면 한 장 빼기에 쓸 자료를 DB 에서 읽는다."""

from __future__ import annotations

from sqlalchemy.orm import Session

from models import OrderAttachment


def find_attachment(db: Session, order_id: int, attachment_id: int) -> OrderAttachment | None:
    """이 주문에 붙은 첨부 하나. 다른 주문의 첨부면 ``None`` 이다."""
    return db.query(OrderAttachment).filter(
        OrderAttachment.id == attachment_id, OrderAttachment.order_id == order_id).first()
