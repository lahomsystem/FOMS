"""네이버 결제를 붙일 만한 우리 주문을 읽는다."""

from __future__ import annotations

from collections.abc import Collection
from datetime import datetime
from typing import Any, Optional

from sqlalchemy import or_
from sqlalchemy.orm import Query, Session

from models import Order


def attachable_orders(session: Session, *, except_order_id: Optional[int]) -> Query:
    """붙일 수 있는지 살펴볼 주문. 뒤의 조건은 부르는 쪽이 더한다.

    휴지통에 있는 주문도 넣는다. 빼면 담당자가 그 주문이 없었다고 읽는다. 초안은 뺀다.

    Args:
        session: DB 세션.
        except_order_id: 이미 붙어 있는 주문. 자기 자신은 후보가 아니다.
    """
    query = session.query(Order).filter(Order.active_including_trashed_filter())
    if except_order_id:
        query = query.filter(Order.id != int(except_order_id))
    return query


def received_since(orders: Query, since: datetime) -> Query:
    """이 시각 뒤에 만든 주문만 남긴다."""
    return orders.filter(Order.created_at >= since)


def with_phone(orders: Query, digits: str, *, limit: int) -> list[Order]:
    """전화번호 숫자가 같은 주문을 새것부터 읽는다.

    색인이 있는 ``erp_phone_digits`` 만 본다. ``orders.phone`` 은 전화가 바뀌어도 옛 값이 남는다.
    """
    return (orders.filter(Order.erp_phone_digits == digits)
            .order_by(Order.created_at.desc()).limit(limit).all())


def with_name_containing(orders: Query, name: str, *, limit: int) -> list[Order]:
    """고객 이름에 이 글자가 들어 있는 주문을 새것부터 읽는다."""
    return (orders.filter(Order.customer_name.contains(name, autoescape=True))
            .order_by(Order.created_at.desc()).limit(limit).all())


def with_address_containing(orders: Query, part: str, *, limit: int) -> list[Order]:
    """주소에 이 글자가 들어 있는 주문을 새것부터 읽는다."""
    return (orders.filter(Order.address.contains(part, autoescape=True))
            .order_by(Order.created_at.desc()).limit(limit).all())


def matching_any(orders: Query, clauses: list[Any], *, limit: int) -> list[Order]:
    """조건 가운데 하나라도 맞는 주문을 번호가 큰 것부터 읽는다."""
    return orders.filter(or_(*clauses)).order_by(Order.id.desc()).limit(limit).all()


def orders_by_id(session: Session, order_ids: Collection[int]) -> dict[int, Order]:
    """주문 번호로 주문을 읽어 번호를 열쇠로 돌려준다."""
    rows = session.query(Order).filter(Order.id.in_(order_ids)).all()
    return {int(order.id): order for order in rows}
