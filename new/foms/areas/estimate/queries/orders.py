"""견적에 이을 주문을 찾는다."""
from __future__ import annotations

from typing import Any

from sqlalchemy import or_

from foms.core.db import get_db
from models import Order

_MOST = 50


def find_order(order_id: Any) -> Order | None:
    """지우지 않은 주문 하나. 없으면 None 이다."""
    return get_db().query(Order).filter(Order.id == order_id, Order.active_filter()).first()


def orders_named(name: str, filters: list[Any]) -> list[Order]:
    """고객명에 이 글이 든 주문을 새로 만든 것부터 50건까지 찾는다. 주문 줄과 주문 문서의 이름을 모두 본다."""
    pattern = f"%{name}%"
    name_in_document = Order.structured_data[("parties", "customer", "name")].as_string()
    return get_db().query(Order).filter(
        Order.active_filter(), *filters,
        or_(Order.customer_name.ilike(pattern), name_in_document.ilike(pattern)),
    ).order_by(Order.created_at.desc()).limit(_MOST).all()
