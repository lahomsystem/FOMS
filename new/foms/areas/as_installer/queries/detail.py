"""AS 한 건 상세에 쓸 주문과 첨부를 읽는다."""

from __future__ import annotations

from typing import Any

from foms.services.as_dashboard_helpers import erp_as_scope_condition
from models import Order, OrderAttachment


def find_as_order(db: Any, order_id: int) -> Order | None:
    """지워지지 않은 AS 주문 하나. AS 가 아니거나 없으면 None."""
    return (db.query(Order).filter(Order.active_filter()).filter(erp_as_scope_condition())
            .filter(Order.id == order_id).first())


def as_attachments(db: Any, order_id: int) -> list[OrderAttachment]:
    """그 주문의 AS 첨부와 시공 첨부."""
    return (db.query(OrderAttachment)
            .filter(OrderAttachment.order_id == order_id)
            .filter(OrderAttachment.category.in_(("as", "construction"))).all())
