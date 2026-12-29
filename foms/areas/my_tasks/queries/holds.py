"""다시 확인할 날이 된 보류 주문을 읽는다."""

from __future__ import annotations

from sqlalchemy.orm import Session, scoped_session

from foms.services.order_hold.due import CHECK_DATE, ever_dated
from models import Order

__all__ = ["orders_to_check"]


def orders_to_check(db: Session | scoped_session, today: str) -> list[Order]:
    """확인할 날이 오늘이거나 이미 지난 보류 주문. 누가 확인하는지는 가리지 않는다."""
    return (
        db.query(Order)
        .filter(Order.active_filter(), ever_dated(), CHECK_DATE != "", CHECK_DATE <= today)
        .order_by(CHECK_DATE, Order.id)
        .all()
    )
