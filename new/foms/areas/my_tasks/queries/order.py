"""처리 창에 담을 주문 한 건을 통째로 읽는다."""

from __future__ import annotations

from sqlalchemy.orm import Session, scoped_session

from models import Order

__all__ = ["whole_order"]


def whole_order(db: Session | scoped_session, order_id: int) -> Order | None:
    """주문 한 건. 누구 주문인지는 가리지 않으므로 부르는 쪽이 먼저 `my_orders` 로 확인한다."""
    return db.get(Order, order_id)
