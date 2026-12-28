"""협력사 화면의 주소."""

from __future__ import annotations

from foms.areas.partner_portal.routes import as_intake, calendar, channel_push, drawing, notices, order_delete, orders, pages, statement_api, statement_pages

__all__ = ["NEW_VIEWS"]

NEW_VIEWS = {
    "partner_api.create_order": orders.create_order,
    "partner_api.upload_file": orders.upload_file,
    "partner_api.link_attachment": orders.link_attachment,
    "partner_api.change_manager": orders.change_manager,
    "partner_api.update_items": orders.update_items,
    "partner_api.update_info": orders.update_info,
    "partner_api.construction_calendar": calendar.construction_calendar,
    "partner_api.update_my_phone": orders.update_my_phone,
    "partner_api.approve_drawing": drawing.approve_drawing,
    "partner_api.confirm_drawing_receipt": drawing.confirm_drawing_receipt,
    "partner_api.request_revision": drawing.request_revision,
    "partner_api.order_logo": orders.order_logo,
    "partner_channel_push.preview_channel_push": channel_push.preview_channel_push,
    "partner_channel_push.send_channel_push": channel_push.send_channel_push,
    "partner_channel_push.request_drawing": channel_push.request_drawing,
    "partner_notice.ack_notice": notices.ack_notice,
    "partner_order_delete.delete_order": order_delete.delete_order,
    "partner_as.as_form": as_intake.as_form,
    "partner_as.register_as": as_intake.register_as,
    "partner_as.edit_as": as_intake.edit_as,
    "partner_as.upload_as_file": as_intake.upload_as_file,
    "partner_as.push_as": as_intake.push_as,
    "partner_portal.notices": pages.notices,
    "partner_portal.home": pages.home,
    "partner_portal.shipments": pages.shipments,
    "partner_portal.new_order": pages.new_order,
    "partner_portal.order_detail": pages.order_detail,
    "partner_statements_api.ack": statement_api.api_ack,
    "partner_statements_api.ask": statement_api.api_ask,
    "partner_statements_portal.ledger": statement_pages.ledger,
    "partner_statements_portal.export": statement_pages.export,
    "partner_statements_portal.view": statement_pages.view,
    "partner_statements_portal.print_form": statement_pages.print_form,
}
