"""단계를 바꿀 때 읽는 것."""

from typing import Any

from sqlalchemy.orm import Session

from models import Order


def find_order(db: Session, order_id: Any) -> Order | None:
    """그 번호의 주문. 휴지통에 있는 주문도 준다."""
    return db.query(Order).filter(Order.id == order_id).first()


def find_orders(db: Session, order_ids: list[int]) -> list[Order]:
    """그 번호들의 주문. 없는 번호는 빠지고, 휴지통에 있는 주문도 준다."""
    return db.query(Order).filter(Order.id.in_(order_ids)).all()  # perf-ok: 번호 목록으로 한 번만 읽는다
