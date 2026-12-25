"""단계를 바꿀 때 읽는 것."""

from typing import Any

from sqlalchemy.orm import Session

from models import Order


def find_order(db: Session, order_id: Any) -> Order | None:
    """그 번호의 주문. 휴지통에 있는 주문도 준다."""
    return db.query(Order).filter(Order.id == order_id).first()
