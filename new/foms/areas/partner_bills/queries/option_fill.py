"""옵션이 빈 협력사 주문에 옵션을 채운다 — DB 읽고 쓰기."""

from __future__ import annotations

from models import OrderItemOption


def _filled(db, order_ids: list[int]) -> set[tuple[int, str]]:
    if not order_ids:
        return set()
    return {(oid, uid) for oid, uid in db.query(OrderItemOption.order_id, OrderItemOption.item_uid).filter(
        OrderItemOption.order_id.in_(order_ids), OrderItemOption.stage == "CURRENT").all()}
