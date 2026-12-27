"""도면 고치기가 볼 주문을 DB 에서 읽는다."""

from __future__ import annotations

from typing import Any, Optional

from models import Order


def read_order(db: Any, order_id: int) -> Optional[Order]:
    """그 번호의 주문. 지운 주문도 돌려주고, 같은 세션에 이미 읽어 둔 주문이면 다시 묻지 않는다."""
    return db.get(Order, order_id)


def read_active_order(db: Any, order_id: int) -> Optional[Order]:
    """지우지 않은 ERP 주문. 없으면 None."""
    return db.query(Order).filter(Order.id == order_id, Order.active_filter(), Order.is_erp_order.is_(True)).first()
