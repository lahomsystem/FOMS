"""주문에 생긴 일을 기록 한 줄과 감사 한 줄로 함께 남긴다."""

from __future__ import annotations

import datetime
from typing import Any

from foms.services.audit_message_display import describe_order_action
from foms.services.orders.audit_order_context import order_audit_context
from models import Order, OrderEvent, SecurityLog


def add_event_and_audit(db: Any, user: Any, order: Order, kind: str, payload: dict[str, Any], note: str,
                        now: datetime.datetime) -> OrderEvent:
    """기록과 감사를 같은 트랜잭션에 넣고 기록 줄을 돌려준다. 커밋은 부르는 쪽이 한다."""
    event = OrderEvent(order_id=order.id, event_type=kind, payload=payload, created_by_user_id=user.id, created_at=now)
    db.add(event)
    db.flush()
    context = order_audit_context(order)
    db.add(SecurityLog(user_id=user.id, action=kind, target_type="order", target_id=int(order.id),
                       message=describe_order_action(order_id=order.id, action=kind, note=note, **context),
                       detail={**payload, **context}))
    return event
