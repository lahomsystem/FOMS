"""주문 저장 구역의 주소. 옛 주소마다 새 view 를 잇는다."""

from __future__ import annotations

from foms.areas.order_save.routes import draft, patch, payment_confirm, put, read

__all__ = ["NEW_VIEWS"]

#: 옛 endpoint 이름 → 새 view.
NEW_VIEWS = {
    "erp_orders_structured.api_get_order_structured": read.api_get_order_structured,
    "erp_orders_structured.api_get_order_detail_payload": read.api_get_order_detail_payload,
    "erp_orders_structured.api_patch_order_structured_fields": patch.api_patch_order_structured_fields,
    "erp_orders_structured.api_put_order_structured": put.api_put_order_structured,
    "erp_orders_structured.api_payment_confirm": payment_confirm.api_payment_confirm,
    "erp_orders_structured.api_erp_create_draft": draft.api_erp_create_draft,
    "erp_orders_structured.api_erp_draft_autosave": draft.api_erp_draft_autosave,
    "erp_orders_structured.api_erp_get_draft": draft.api_erp_get_draft,
    "erp_orders_structured.api_erp_discard_draft": draft.api_erp_discard_draft,
}
