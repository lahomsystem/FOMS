"""주문 휴지통 구역의 주소. 옛 주소마다 새 view 를 잇는다."""

from __future__ import annotations

from foms.areas.order_trash.routes import mobile, page

__all__ = ["NEW_VIEWS"]

#: 옛 endpoint 이름 → 새 view.
NEW_VIEWS = {
    "order_trash.delete_order": page.delete_order,
    "order_trash.trash": page.trash,
    "order_trash.restore_orders": page.restore_orders,
    "orders.mobile_delete_order": mobile.mobile_delete_order,
    "orders.mobile_restore_order": mobile.mobile_restore_order,
}
