"""협력사 관리의 주소."""

from __future__ import annotations

from foms.areas.partner_admin.routes import pages, price_list

__all__ = ["NEW_VIEWS"]

NEW_VIEWS = {
    "admin.partners": pages.partners,
    "admin.partner_price_list": pages.partner_price_list,
    "admin.partner_statement_profile": pages.partner_statement_profile,
    "admin.partners_create": pages.partners_create,
    "admin.partners_toggle": pages.partners_toggle,
    "admin.partners_upload_logo": pages.partners_upload_logo,
    "admin.partners_logo": pages.partners_logo,
    "admin.partners_add_user": pages.partners_add_user,
    "admin.partners_toggle_user": pages.partners_toggle_user,
    "admin.partners_set_user_phone": pages.partners_set_user_phone,
    "admin.partners_reset_password": pages.partners_reset_password,
    "partner_price_list_api.list_price_lists": price_list.api_list_price_lists,
    "partner_price_list_api.get_price_list": price_list.api_get_price_list,
    "partner_price_list_api.import_price_list": price_list.api_import_price_list,
    "partner_price_list_api.save_price_list": price_list.api_save_price_list,
    "partner_price_list_api.get_statement_profile": price_list.api_get_statement_profile,
    "partner_price_list_api.save_statement_profile": price_list.api_save_statement_profile,
}
