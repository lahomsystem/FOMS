"""협력사 거래명세서 구역 시험이 쓰는 이름마다 옛 자리와 새 자리를 적은 표."""
from __future__ import annotations

from typing import Any

from tests.support.area_paths import AreaPaths

_CALC = "foms.services.partners.statement_calc"
_EDITS = "foms.services.partners.statement_edits"
_PAYMENTS = "foms.services.partners.payments"
_REMINDER = "foms.services.partners.statement_reminder"

_NEW_CALC = "foms.areas.partner_bills.service.statement_calc"
_NEW_EDITS = "foms.areas.partner_bills.service.statement_edits"
_NEW_PAYMENTS = "foms.areas.partner_bills.service.payments"
_NEW_REMINDER = "foms.areas.partner_bills.service.statement_reminder"

_CODE = {
    # 금액 셈
    "apply_width_minus": (f"{_CALC}:apply_width_minus", f"{_NEW_CALC}:apply_width_minus"),
    "calc_item": (f"{_CALC}:calc_item", f"{_NEW_CALC}:calc_item"),
    "line_width": (f"{_CALC}:line_width", f"{_NEW_CALC}:line_width"),
    "parse_mm": (f"{_CALC}:parse_mm", f"{_NEW_CALC}:parse_mm"),
    "summarize": (f"{_CALC}:summarize", f"{_NEW_CALC}:summarize"),
    "width_qty": (f"{_CALC}:width_qty", f"{_NEW_CALC}:width_qty"),
    # 직원이 고친 줄 이어받기
    "_carry_edits": (f"{_EDITS}:_carry_edits", f"{_NEW_EDITS}:_carry_edits"),
    "_set_price": (f"{_EDITS}:_set_price", f"{_NEW_EDITS}:_set_price"),
    # 협력사가 보는 명세서
    "order_statements": ("foms.services.partners.statement_partner:order_statements",
                         "foms.areas.partner_bills.service.statement_partner:order_statements"),
    # 입금 나눠 붙이기
    "allocate": (f"{_PAYMENTS}:allocate", f"{_NEW_PAYMENTS}:allocate"),
    "unpaid_order_ids": (f"{_PAYMENTS}:unpaid_order_ids", f"{_NEW_PAYMENTS}:unpaid_order_ids"),
    # 명세서 발행 재촉
    "REMINDER_NOTIFICATION_TYPE": (f"{_REMINDER}:NOTIFICATION_TYPE", f"{_NEW_REMINDER}:NOTIFICATION_TYPE"),
    "remind_unissued_partner_statements": (f"{_REMINDER}:remind_unissued_partner_statements",
                                           f"{_NEW_REMINDER}:remind_unissued_partner_statements"),
    # 명세서 화면
    "drawing_card": ("foms.api.partner_statements_staff:drawing_card", "foms.areas.partner_bills.service.drawing_card:drawing_card"),
    "korean_amount": ("foms.services.partners.statement_view:korean_amount",
                      "foms.areas.partner_bills.service.statement_view:korean_amount"),
    "product_names": ("foms.services.partners.width_presets:product_names",
                      "foms.areas.partner_bills.service.width_presets:product_names"),
}

_TABLE = AreaPaths("partner_bills", _CODE, {}, {})


def __getattr__(name: str) -> Any:
    return _TABLE.get(name)
