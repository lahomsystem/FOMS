"""AS 도면 구역의 주소. 옛 주소마다 새 view 를 잇는다."""

from __future__ import annotations

from foms.areas.drawing_as.routes import drawing, drawing_files

__all__ = ["NEW_VIEWS"]

#: 옛 endpoint 이름 → 새 view.
NEW_VIEWS = {
    "erp_orders_as_drawing.api_as_drawing_cancel": drawing.api_as_drawing_cancel,
    "erp_orders_as_drawing.api_as_drawing_confirm": drawing.api_as_drawing_confirm,
    "erp_orders_as_drawing.api_as_drawing_get": drawing.api_as_drawing_get,
    "erp_orders_as_drawing.api_as_drawing_request": drawing.api_as_drawing_request,
    "erp_orders_as_drawing.api_as_drawing_request_revision": drawing.api_as_drawing_request_revision,
    "erp_orders_as_drawing.api_as_drawing_start": drawing.api_as_drawing_start,
    "erp_orders_as_drawing.api_as_drawing_transfer": drawing.api_as_drawing_transfer,
    "erp_orders_as_drawing_files.api_as_drawing_file_remove": drawing_files.api_as_drawing_file_remove,
    "erp_orders_as_drawing_files.api_as_drawing_files_add": drawing_files.api_as_drawing_files_add,
}
