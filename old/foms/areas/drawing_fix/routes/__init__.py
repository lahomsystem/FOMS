"""도면 고치기 구역의 주소. 옛 주소마다 새 view 를 잇는다."""

from __future__ import annotations

from foms.areas.drawing_fix.routes import fix, read, sheet_factory

__all__ = ["NEW_VIEWS"]

#: 옛 endpoint 이름 → 새 view.
NEW_VIEWS = {
    "erp_orders_drawing_fix.api_drawing_fix_request_check": fix.api_drawing_fix_request_check,
    "erp_orders_drawing_fix.api_drawing_fix_request_reject": fix.api_drawing_fix_request_reject,
    "erp_orders_drawing_fix.api_drawing_fix_start": fix.api_drawing_fix_start,
    "erp_orders_drawing_fix.api_drawing_fix_stop": fix.api_drawing_fix_stop,
    "erp_orders_drawing.api_drawing_fix_progress": read.api_drawing_fix_progress,
    "erp_orders_sheet_factory.api_order_sheet_factory": sheet_factory.api_order_sheet_factory,
}
