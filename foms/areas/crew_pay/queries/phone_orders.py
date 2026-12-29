"""내 시공비 줄과 문의에 붙일 주문을 읽는다."""
from __future__ import annotations

from typing import Any

from models import Order


def orders_by_id(db: Any, ids: list[int]) -> dict[int, Order]:
    return {int(o.id): o for o in db.query(Order).filter(Order.id.in_(ids)).all()} if ids else {}


def customer_names(db: Any, ids: set[int]) -> dict[int, str]:
    if not ids:
        return {}
    rows = db.query(Order.id, Order.customer_name).filter(Order.id.in_(ids)).all()
    return {int(oid): str(name or "").strip() for oid, name in rows}
