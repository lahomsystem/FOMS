"""도면 확인과 수정 요청 구역의 주소. 옛 주소마다 새 view 를 잇는다."""

from __future__ import annotations

from foms.areas.drawing_confirm.routes import item_cancel, receipt, remove, revision

__all__ = ["NEW_VIEWS"]

#: 옛 endpoint 이름 → 새 view.
NEW_VIEWS = {
    "erp_orders_item_cancel.api_order_item_cancel_after_confirm": item_cancel.api_order_item_cancel_after_confirm,
    "erp_orders_draftsman.api_order_confirm_drawing_receipt": receipt.api_order_confirm_drawing_receipt,
    "erp_orders_drawing_remove.api_drawing_remove_one": remove.api_drawing_remove_one,
    "erp_orders_revision.api_order_cancel_revision_request": revision.api_order_cancel_revision_request,
    "erp_orders_revision.api_order_edit_revision_request": revision.api_order_edit_revision_request,
    "erp_orders_revision.api_order_request_revision": revision.api_order_request_revision,
}
