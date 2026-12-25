"""지우거나 되살릴 주문을 찾는다."""

from __future__ import annotations

from sqlalchemy.orm import Session

from models import Order


def find_live_order(db: Session, order_id: int) -> Order | None:
    """그 번호의 주문. 이미 휴지통에 있으면 None 이다."""
    return db.query(Order).filter(Order.id == order_id, Order.active_filter()).first()


def find_trashed_order(db: Session, order_id: int) -> Order | None:
    """휴지통에 있는 그 번호의 주문. 휴지통에 없으면 None 이다."""
    return db.query(Order).filter(Order.id == order_id, Order.deleted_at.isnot(None)).first()
