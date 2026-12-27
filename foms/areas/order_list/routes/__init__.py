"""주문 목록 구역의 주소. 옛 주소마다 새 view 를 잇는다."""

from __future__ import annotations

from foms.areas.order_list.routes import bulk, copy, page

__all__ = ["NEW_VIEWS"]

#: 옛 endpoint 이름 → 새 view.
NEW_VIEWS = {
    "order_pages.orders_index_alias": page.orders_index_alias,
    "order_pages.index": page.index,
    "order_pages.bulk_action": bulk.bulk_action,
    "orders.copy_orders": copy.copy_orders,
}
