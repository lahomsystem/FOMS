"""다시 확인할 날이 된 보류를 찾는다."""

from __future__ import annotations

from typing import Any

from sqlalchemy import select

from foms.services.order_hold.reasons import stage_of
from foms.services.order_hold.schemas import CHANGED_EVENT, HELD_EVENT
from foms.services.order_hold.scope import read_hold_doc
from models import Order, OrderEvent

CHECK_DATE = Order.structured_data[("workflow", "hold", "check_date")].as_string()


def ever_dated() -> Any:
    """확인할 날을 적은 적이 있는 주문. 문서를 여는 일이 무거워, 이력으로 먼저 좁힌다."""
    dated = select(OrderEvent.order_id).where(OrderEvent.event_type.in_((HELD_EVENT, CHANGED_EVENT)))
    return Order.id.in_(dated)


def due_hold(order: Order, today: str) -> dict[str, Any]:
    """확인할 날이 ``today`` 이거나 이미 지난 보류. 그런 보류가 없거나 완료한 주문이면 빈 dict 다."""
    hold = read_hold_doc(order.structured_data)
    check_date = hold.get("check_date") or ""
    return hold if check_date and check_date <= today and stage_of(order) else {}
