"""주문 목록에서 고른 주문을 번호로 읽는다."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from models import Order


def orders_by_number(db: Any, order_ids: Iterable[int]) -> dict[int, Order]:
    """고른 주문을 한 번에 읽어 번호로 찾게 한다. 휴지통에 있거나 없는 주문은 빠진다."""
    found = db.query(Order).filter(Order.id.in_(order_ids), Order.active_filter()).all()
    return {order.id: order for order in found}


def lock_orders_by_number(db: Any, order_ids: Iterable[int]) -> dict[int, Order]:
    """상태를 바꿀 주문을 번호 차례로 한꺼번에 잠그며 읽는다. 휴지통에 있거나 없는 주문은 빠진다.

    저장을 마칠 때까지 남의 저장이 끼어들지 못해, 먼저 읽어 둔 옛 값이 다시 적히지 않는다.
    """
    query = db.query(Order).filter(Order.id.in_(order_ids), Order.active_filter()).order_by(Order.id)
    return {order.id: order for order in query.populate_existing().with_for_update().all()}


def lock_orders_to_copy(db: Any, order_ids: Iterable[int]) -> dict[int, Order]:
    """복사할 주문을 번호 차례로 잠그며 읽는다.

    두 사람이 같은 주문들을 서로 다른 차례로 골라도 늘 작은 번호부터 잠가서, 서로를 기다리다 멈추는 일이 없다.
    """
    query = db.query(Order).filter(Order.id.in_(order_ids), Order.not_deleted_filter())
    return {order.id: order for order in query.order_by(Order.id.asc()).with_for_update().all()}
