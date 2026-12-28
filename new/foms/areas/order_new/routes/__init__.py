"""주문 등록 구역의 주소. 옛 주소마다 새 view 를 잇는다."""

from __future__ import annotations

from foms.areas.order_new.routes import drafts, page, send

__all__ = ["NEW_VIEWS"]

#: 옛 endpoint 이름 → 새 view.
NEW_VIEWS = {
    "order_pages.add_order": page.add_order,
    "erp_order_draft.api_get_order_draft": drafts.api_get_order_draft,
    "erp_order_draft.api_list_order_drafts": drafts.api_list_order_drafts,
    "erp_order_draft.api_put_order_draft": drafts.api_put_order_draft,
    "erp_order_draft.api_delete_order_draft": drafts.api_delete_order_draft,
    "erp_order_draft.api_upload_order_draft_attachment": drafts.api_upload_order_draft_attachment,
    "erp_order_draft.api_submit_order_draft": drafts.api_submit_order_draft,
    "erp_order_draft_send.api_draft_alimtalk_preview": send.api_draft_alimtalk_preview,
    "erp_order_draft_send.api_draft_alimtalk_send": send.api_draft_alimtalk_send,
    "erp_order_draft_send.api_draft_channel_push_preview": send.api_draft_channel_push_preview,
    "erp_order_draft_send.api_draft_channel_push_send": send.api_draft_channel_push_send,
}
