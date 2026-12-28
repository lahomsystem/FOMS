"""제품 시공 끝 되돌리기가 읽는 것."""

from sqlalchemy.orm import Session

from models import Order


def order_exists(db: Session, order_id: int) -> bool:
    """지우지 않은 그 번호의 주문이 있는가(번호 칸만 읽는다)."""
    return db.query(Order.id).filter(Order.id == order_id, Order.not_deleted_filter()).first() is not None
