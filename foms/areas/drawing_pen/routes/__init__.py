"""확정 도면 펜 구역의 주소. 옛 주소마다 새 view 를 잇는다."""

from __future__ import annotations

from foms.areas.drawing_pen.routes import final_pen

__all__ = ["NEW_VIEWS"]

#: 옛 endpoint 이름 → 새 view.
NEW_VIEWS = {
    "erp_orders_final_pen.api_order_final_pen_get": final_pen.api_order_final_pen_get,
    "erp_orders_final_pen.api_order_final_pen_put": final_pen.api_order_final_pen_put,
}
