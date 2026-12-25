"""고칠 주문을 찾는다."""

from sqlalchemy.orm import Session

from models import Order


def find_order(db: Session, order_id: int) -> Order | None:
    """지우지 않은 주문. 없으면 None."""
    return db.query(Order).filter(Order.id == order_id, Order.not_deleted_filter()).first()
