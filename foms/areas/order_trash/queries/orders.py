"""지우거나 되살릴 주문을 찾는다."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from sqlalchemy import String
from sqlalchemy.orm import Session

from models import Order


def find_live_order(db: Session, order_id: int) -> Order | None:
    """그 번호의 주문. 이미 휴지통에 있으면 None 이다."""
    return db.query(Order).filter(Order.id == order_id, Order.active_filter()).first()


def find_trashed_order(db: Session, order_id: int) -> Order | None:
    """휴지통에 있는 그 번호의 주문. 휴지통에 없으면 None 이다."""
    return db.query(Order).filter(Order.id == order_id, Order.deleted_at.isnot(None)).first()


def lock_order(db: Session, order_id: int) -> Order | None:
    """그 번호의 주문을 잠그고 읽는다. 커밋하거나 되감을 때까지 다른 사람은 이 주문을 못 고친다."""
    return db.query(Order).filter(Order.id == order_id).with_for_update().one_or_none()


def find_trashed_orders(db: Session, order_ids: list[int]) -> list[Order]:
    """고른 번호 가운데 휴지통에 있는 주문."""
    return (
        db.query(Order)
        .filter(Order.id.in_(order_ids), Order.deleted_at.isnot(None))
        .all()  # perf-ok
    )


def list_trash(db: Session, columns: Sequence[Any], search_term: str) -> list[Any]:
    """휴지통에 있는 주문의 칸들을 늦게 지운 것부터. 찾는 글이 있으면 그 글이 든 주문만 준다."""
    query = db.query(*columns).filter(Order.deleted_at.isnot(None))
    if search_term:
        search_pattern = f"%{search_term}%"
        query = query.filter(
            (Order.customer_name.like(search_pattern))
            | (Order.phone.like(search_pattern))
            | (Order.address.like(search_pattern))
            | (Order.product.like(search_pattern))
            | (Order.options.like(search_pattern))
            | (Order.notes.like(search_pattern))
            | (Order.structured_data.cast(String).like(search_pattern))
        )
    return query.order_by(Order.deleted_at.desc()).all()
