"""시공 처리를 취소하고 AS방에 알릴 때 보는 주문과 이벤트를 읽는다."""

from typing import Any, Optional

from sqlalchemy import func

from models import Order, OrderEvent


def live_order(db: Any, order_id: int) -> Optional[Order]:
    """지우지 않은 주문(없으면 None)."""
    return db.query(Order).filter(Order.id == order_id, Order.active_filter()).first()


def last_event_id(db: Any, order_id: int) -> int:
    """주문에 맨 나중에 남은 이벤트의 번호. 이벤트가 없으면 0."""
    return db.query(func.max(OrderEvent.id)).filter(OrderEvent.order_id == order_id).scalar() or 0


def event_types_after(db: Any, order_id: int, event_id: int) -> list[str]:
    """그 번호 뒤에 주문에 남은 이벤트의 종류."""
    rows = db.query(OrderEvent.event_type).filter(
        OrderEvent.order_id == order_id, OrderEvent.id > event_id).distinct()
    return [str(kind or "") for (kind,) in rows]
