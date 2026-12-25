"""주문 찾기 구역의 주소. 옛 주소마다 새 view 를 잇는다."""

from __future__ import annotations

from foms.areas.order_lookup.routes import api, storage

__all__ = ["NEW_VIEWS"]

#: 옛 endpoint 이름 → 새 view.
NEW_VIEWS = {
    "orders.api_orders_nearby": api.api_orders_nearby,
    "orders.api_orders": api.api_orders,
    "orders.api_open_orders_for_customer": api.api_open_orders_for_customer,
    "storage_dashboard.storage_dashboard": storage.storage_dashboard,
    "storage_dashboard.update_storage_field": storage.update_storage_field,
}
