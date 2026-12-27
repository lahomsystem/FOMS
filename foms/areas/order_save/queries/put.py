"""주문 문서를 통째로 저장할 때 DB 에서 읽는 것."""

from __future__ import annotations

from typing import Any, Optional

from models import Order


def find_order(db: Any, order_id: int) -> Optional[Order]:
    """지우지 않은 주문 하나."""
    return db.query(Order).filter(Order.id == order_id, Order.not_deleted_filter()).first()


def latest_version(db: Any, order_id: int) -> Any:
    """지금 DB 에 있는 판 번호."""
    return db.query(Order.mutation_version).filter(Order.id == order_id).scalar()
