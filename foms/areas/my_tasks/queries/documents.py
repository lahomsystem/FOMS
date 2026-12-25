"""주문을 문서째 읽거나, 줄에 적을 칸만 읽는다."""

from __future__ import annotations

from collections.abc import Collection
from typing import Any, NamedTuple

from sqlalchemy.orm import Session, scoped_session

from models import Order, OrderAssignment

__all__ = ["RowWords", "row_words", "sales_owners", "whole_orders"]


class RowWords(NamedTuple):
    """줄에 적을 것을 만드는 데 쓰는 칸. 글이 없으면 빈 글이다."""

    name: str
    phone: str
    address: str
    items: Any


def whole_orders(db: Session | scoped_session, order_ids: Collection[int]) -> dict[int, Order]:
    """주문을 문서째 읽는다. 문서가 커서 꼭 필요한 주문만 부른다."""
    if not order_ids:
        return {}
    return {order.id: order for order in db.query(Order).filter(Order.id.in_(order_ids))}


def row_words(db: Session | scoped_session, order_ids: Collection[int]) -> dict[int, RowWords]:
    """이름 · 전화 · 주소 · 품목만 꺼낸다. 문서에 없으면 옛 칸의 값을 쓴다."""
    if not order_ids:
        return {}
    doc = Order.structured_data
    rows = db.query(
        Order.id,
        doc[("parties", "customer", "name")].as_string(),
        Order.customer_name,
        doc[("parties", "customer", "phone")].as_string(),
        Order.phone,
        doc[("site", "address_full")].as_string(),
        doc[("site", "address_main")].as_string(),
        Order.address,
        doc["items"],
    ).filter(Order.id.in_(order_ids))
    return {
        row[0]: RowWords(
            name=str(row[1] or row[2] or ""),
            phone=str(row[3] or row[4] or ""),
            address=str(row[5] or row[6] or row[7] or ""),
            items=row[8],
        )
        for row in rows
    }


def sales_owners(
    db: Session | scoped_session, order_ids: Collection[int]
) -> dict[int, set[int]]:
    """주문마다 지정된 영업 담당의 번호. 지정이 없는 주문도 빈 묶음으로 들어 있다."""
    owners: dict[int, set[int]] = {order_id: set() for order_id in order_ids}
    if order_ids:
        rows = db.query(OrderAssignment.order_id, OrderAssignment.user_id).filter(
            OrderAssignment.order_id.in_(order_ids),
            OrderAssignment.domain == "SALES",
            OrderAssignment.active.is_(True),
        )
        for order_id, user_id in rows:
            owners[order_id].add(user_id)
    return owners
