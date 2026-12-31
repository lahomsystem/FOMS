"""고칠 주문을 찾는다."""

from sqlalchemy.orm import Session

from models import Order


def find_order(db: Session, order_id: int) -> Order | None:
    """지우지 않은 주문. 없으면 None."""
    return db.query(Order).filter(Order.id == order_id, Order.not_deleted_filter()).first()


def lock_order(db: Session, order_id: int) -> Order | None:
    """지우지 않은 주문을 잠그고 읽는다. 없으면 None.

    다른 사람이 저장하는 중이면 끝나기를 기다린다. 먼저 읽으면 그 사람이 적은 것을 옛 문서로 덮어쓴다.
    """
    return (db.query(Order).filter(Order.id == order_id, Order.not_deleted_filter())
            .populate_existing().with_for_update().first())
