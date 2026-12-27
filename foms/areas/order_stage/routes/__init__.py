"""주문 단계 구역의 주소. 옛 주소마다 새 view 를 잇는다."""

from __future__ import annotations

from foms.areas.order_stage.routes import complete, override, status

__all__ = ["NEW_VIEWS"]

#: 옛 endpoint 이름 → 새 view.
NEW_VIEWS = {
    "orders.update_order_status": status.update_order_status,
    "orders.bulk_update_order_status": status.bulk_update_order_status,
    "orders.api_bulk_stage_override": override.api_bulk_stage_override,
    "orders.api_order_stage_override": override.api_order_stage_override,
    "erp_orders_cs.api_cs_complete": complete.api_cs_complete,
    "orders.api_order_item_construction_done_undo": complete.api_order_item_construction_done_undo,
}
