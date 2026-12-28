"""재시공을 기다리는 주문과 재시공 사진을 DB 에서 읽는다."""

from __future__ import annotations

from typing import Any

from foms.services.orders import remake_state
from models import Order, OrderAttachment


def received_remake_orders(orders_query: Any) -> list[Any]:
    """도면팀이 아직 길을 고르지 않은 재시공 주문의 (번호, 고객 이름). 먼저 받은 것부터 100건까지."""
    return (orders_query.filter(Order.remake_status == remake_state.RECEIVED)
            .with_entities(Order.id, Order.customer_name).order_by(Order.id).limit(100).all())


def attachments_of_order(db: Any, order_id: int, ids: list[int]) -> list[OrderAttachment]:
    """이 주문의 첨부 가운데 번호가 ``ids`` 에 드는 것."""
    return db.query(OrderAttachment).filter(OrderAttachment.order_id == order_id, OrderAttachment.id.in_(ids)).all()
