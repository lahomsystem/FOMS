"""정산 실무 탭이 줄로 보여 줄 주문을 읽는다."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session, scoped_session

from foms.areas.settlement.queries.orders import (
    DEFAULT_CHANNEL,
    channel_map,
    fetch_order_rows,
    list_order_filters,
)
from models import Order

__all__ = ["fetch_list_orders"]


def fetch_list_orders(db: Session | scoped_session, partner_org: str = "") -> list[tuple[Any, str]]:
    """시공을 마친 주문과 저마다의 판매 채널을 읽는다. 차례는 정해져 있지 않다."""
    criteria = list_order_filters(partner_org)
    channels = channel_map(db, criteria)
    orders = fetch_order_rows(db, (Order.id, Order.status, Order.customer_name), criteria)
    return [(order, channels.get(int(order.id), DEFAULT_CHANNEL)) for order in orders]
