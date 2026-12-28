"""도면 담당과 전달 구역의 주소. 옛 주소마다 새 view 를 잇는다."""

from __future__ import annotations

from foms.areas.drawing_handoff.routes import cancel_transfer, draftsman, revision_check, transfer

__all__ = ["NEW_VIEWS"]

#: 옛 endpoint 이름 → 새 view.
NEW_VIEWS = {
    "erp_orders_drawing.api_order_cancel_transfer": cancel_transfer.api_order_cancel_transfer,
    "erp_orders_draftsman.api_order_assign_draftsman": draftsman.api_order_assign_draftsman,
    "erp_orders_draftsman.api_orders_batch_assign_draftsman": draftsman.api_orders_batch_assign_draftsman,
    "erp_orders_revision.api_ack_drawing_order_change": revision_check.api_ack_drawing_order_change,
    "erp_orders_revision.api_order_request_revision_check": revision_check.api_order_request_revision_check,
    "erp_orders_drawing.api_drawing_gateway_complete": transfer.api_drawing_gateway_complete,
    "erp_orders_drawing.api_drawing_gateway_upload": transfer.api_drawing_gateway_upload,
    "erp_orders_drawing.api_order_transfer_drawing": transfer.api_order_transfer_drawing,
}
