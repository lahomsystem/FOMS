"""제품 취소와 도면 빼기가 남기는 주문 이벤트 줄과 감사 기록 줄. 저장(commit)은 부른 쪽이 한다."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from foms.areas.drawing_confirm.queries.receipt import add_order_event
from foms.core.auth import log_access
from foms.services.audit_message_display import describe_order_action
from foms.services.orders.audit_order_context import order_audit_context
from models import Order


def add_order_records(
    db: Session, order: Order, *, kind: str, payload: dict[str, Any], note: str, user_id: int,
) -> str | None:
    """주문 이벤트 한 줄과 감사 기록 한 줄을 더하고, 기록에 적은 고객 이름을 돌려준다.

    감사 기록에는 고객 이름까지만 적고 연락처와 주소는 넣지 않는다.
    """
    add_order_event(db, order.id, kind, payload, user_id)
    context = order_audit_context(order)
    log_access(
        describe_order_action(order_id=order.id, action=kind, note=note, **context), user_id,
        auto_commit=False, action=kind, target_type="order", target_id=int(order.id),
        detail={**payload, **context}, db=db)
    return context["customer_name"]
