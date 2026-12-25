"""협력사 거래명세서의 주소."""

from __future__ import annotations

from foms.areas.partner_bills.routes import option_fill, options, pages, payments, statements

__all__ = ["NEW_VIEWS"]

NEW_VIEWS = {
    "partner_options_staff_api.order_partner_options": options.api_order_partner_options,
    "partner_statements_staff_api.pending": statements.api_pending,
    "partner_statements_staff_api.issued": statements.api_issued,
    "partner_statements_staff_api.detail": statements.api_detail,
    "partner_statements_staff_api.open_draft": statements.api_open_draft,
    "partner_statements_staff_api.save": statements.api_save,
    "partner_statements_staff_api.recalc": statements.api_recalc,
    "partner_statements_staff_api.options": statements.api_options,
    "partner_statements_staff_api.correct_options": statements.api_correct_options,
    "partner_statements_staff_api.issue": statements.api_issue,
    "partner_statements_staff_api.revise": statements.api_revise,
    "partner_statements_staff_api.discard": statements.api_discard,
    "partner_statements_staff_api.issue_complete": statements.api_issue_complete,
    "partner_statements_staff_api.answer": statements.api_answer,
    "partner_statements_staff_api.get_width_presets": statements.api_get_width_presets,
    "partner_statements_staff_api.save_width_presets": statements.api_save_width_presets,
    "partner_payments_staff_api.list": payments.api_list,
    "partner_payments_staff_api.record": payments.api_record,
    "partner_payments_staff_api.export": payments.api_export,
    "partner_option_fill_api.fill_list": option_fill.api_fill_list,
    "partner_option_fill_api.fill_get": option_fill.api_fill_get,
    "partner_option_fill_api.fill_save": option_fill.api_fill_save,
    "erp_partner_statements_page.erp_partner_statements": pages.erp_partner_statements,
    "erp_partner_statements_page.erp_partner_statement": pages.erp_partner_statement,
    "erp_partner_statements_page.erp_partner_statement_print": pages.erp_partner_statement_print,
    "erp_partner_statements_page.erp_partner_option_fill": pages.erp_partner_option_fill,
    "erp_partner_statements_page.erp_partner_width_presets": pages.erp_partner_width_presets,
    "partner_statements_staff_api.void": statements.api_void,
    "partner_payments_staff_api.void": payments.api_void,
}
