"""보낼 주문과 그 주문에 올린 첨부를 DB 에서 읽는다."""

from __future__ import annotations

from typing import Any

from foms.services.drawing_confirm_cleanup import exclude_superseded_drawing_rows
from models import Order, OrderAttachment

__all__ = ["active_order", "attachments_of", "attachments_to_choose"]


def active_order(db: Any, order_id: int) -> Order | None:
    """지우지 않은 주문. 없으면 None."""
    return db.query(Order).filter(Order.id == order_id, Order.active_filter()).first()


def attachments_of(db, order_id: int, category: str) -> list[OrderAttachment]:
    """그 주문의 첨부 가운데 한 갈래(``as`` · ``drawing`` …)를 올린 차례대로 읽는다."""
    return (
        db.query(OrderAttachment)
        .filter(OrderAttachment.order_id == order_id, OrderAttachment.category == category)
        .order_by(OrderAttachment.id.asc())
        .all()
    )


def attachments_to_choose(db: Any, order_id: int, category: str, saved: dict[str, Any]) -> list[OrderAttachment]:
    """이 분류로 올린 첨부를 올린 차례대로 돌려준다.

    고객이 도면을 확정해도 교체된 옛 도면의 줄은 지워지지 않고 남는다. 그대로 두면 발주방으로 옛 도면까지 나가므로 여기서 뺀다.

    Args:
        saved: 주문 문서. 어느 도면이 교체됐는지 여기에 적혀 있다.
    """
    return (
        exclude_superseded_drawing_rows(db.query(OrderAttachment), {order_id: saved})
        .filter(OrderAttachment.order_id == order_id, OrderAttachment.category == category)
        .order_by(OrderAttachment.id.asc())
        .all()
    )
