"""네이버 정산 화면이 쓰는 칸 · 이름표 · 고를 수 있는 값과, 값을 화면 꼴로 바꾸는 법."""

from __future__ import annotations

import datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from foms.areas.settlement.queries.channel_ledger import LedgerSpec
from foms.services.integrations.naver_commerce.settle_enums import (
    BANK_TYPES,
    COMMISSION_TYPES,
    PAY_MEANS_TYPES,
    PERIOD_TYPES,
    PRODUCT_ORDER_TYPES,
    SETTLE_METHOD_TYPES,
    SETTLE_TYPES,
    VAT_DETAIL_TYPES,
    VAT_STATUSES,
)
from models import NaverSettleCase, NaverSettleCommission, NaverVatCase

__all__ = [
    "BASES",
    "BASIS_LABELS",
    "DAILY_SUMS",
    "DATE",
    "DEFAULT_BASIS",
    "DEFAULT_GRANULARITY",
    "DEFAULT_LEDGER",
    "DEFAULT_PER_PAGE",
    "ENUM_MAPS",
    "GRANULARITIES",
    "INT",
    "LEDGER_AMOUNT_LABELS",
    "LEDGER_BASES",
    "LEDGER_KINDS",
    "LEDGER_SPEC",
    "MAX_PER_PAGE",
    "MONEY",
    "VAT_AMOUNTS",
    "ZERO",
    "day_text",
    "mask_account_no",
    "money",
    "to_decimal",
]

ZERO = Decimal("0")

#: 장부를 볼 때 고를 수 있는 기준일. 위쪽 합계와 차트는 늘 정산 예정일로 센다.
BASIS_LABELS = {
    "expect": "정산 예정일 기준",
    "complete": "정산 완료일 기준",
    "basis": "정산 기준일 기준",
    "pay": "결제일 기준",
}
BASES = tuple(BASIS_LABELS)
DEFAULT_BASIS = "expect"

GRANULARITIES = ("day", "week", "month")
DEFAULT_GRANULARITY = "day"

LEDGER_KINDS = ("case", "commission", "vat_case")
DEFAULT_LEDGER = "case"

#: 장부 한 쪽에 싣는 행 수의 상한과 기본값.
MAX_PER_PAGE = 200
DEFAULT_PER_PAGE = 60

#: 장부마다 실제로 가진 기준일. 없는 것을 고르면 맨 앞의 것으로 본다.
LEDGER_BASES = {
    "case": ("expect", "complete", "basis", "pay"),
    "commission": ("expect", "complete", "basis"),
    "vat_case": ("basis",),
}

#: 일별 정산에서 더하는 (응답 이름, 표의 칸).
DAILY_SUMS = (
    ("normal", "normal_settle_amount"),
    ("quick", "quick_settle_amount"),
    ("deduction_restore", "deduction_restore_settle_amount"),
    ("commission", "commission_settle_amount"),
    ("benefit", "benefit_settle_amount"),
    ("minus_charge", "minus_charge_amount"),
    ("pay_settle", "pay_settle_amount"),
    ("settle_amount", "settle_amount"),
)

#: 부가세 금액 여덟 가지의 (응답 이름, 표의 칸). 날짜별 표와 건별 장부가 같이 쓴다.
VAT_AMOUNTS = (
    ("total_sales", "total_sales_amount"),
    ("taxation_sales", "taxation_sales_amount"),
    ("tax_exemption_sales", "tax_exemption_sales_amount"),
    ("credit_card", "credit_card_amount"),
    ("cash_income_deduction", "cash_income_deduction_amount"),
    ("cash_outgoing_evidence", "cash_outgoing_evidence_amount"),
    ("cash_exclusion_issuance", "cash_exclusion_issuance_amount"),
    ("other", "other_amount"),
)

#: 코드가 들어 있는 칸 → 코드의 한글 이름표. 장부 행에 `<칸>_label` 로 함께 싣는다.
ENUM_MAPS = {
    "period_type": PERIOD_TYPES,
    "product_order_type": PRODUCT_ORDER_TYPES,
    "settle_type": SETTLE_TYPES,
    "commission_type": COMMISSION_TYPES,
    "pay_means_type": PAY_MEANS_TYPES,
    "settle_method_type": SETTLE_METHOD_TYPES,
    "bank_type": BANK_TYPES,
    "detail_type": VAT_DETAIL_TYPES,
    "status": VAT_STATUSES,
}

#: 장부 칸에 든 값의 종류. 화면 꼴로 바꾸는 법이 종류마다 다르다.
DATE, MONEY, TEXT, INT = "date", "money", "text", "int"

_CASE_FIELDS = (
    ("search_date", DATE),
    ("period_type", TEXT),
    ("settle_basis_date", DATE),
    ("settle_expect_date", DATE),
    ("settle_complete_date", DATE),
    ("pay_date", DATE),
    ("order_id", TEXT),
    ("product_order_id", TEXT),
    ("product_order_type", TEXT),
    ("settle_type", TEXT),
    ("product_id", TEXT),
    ("product_name", TEXT),
    ("purchaser_name", TEXT),
    ("pay_settle_amount", MONEY),
    ("total_pay_commission_amount", MONEY),
    ("free_installment_commission_amount", MONEY),
    ("selling_interlock_commission_amount", MONEY),
    ("benefit_settle_amount", MONEY),
    ("settle_expect_amount", MONEY),
    ("merchant_id", TEXT),
    ("merchant_name", TEXT),
    ("contract_no", TEXT),
    ("link_id", INT),
)

_COMMISSION_FIELDS = (
    ("search_date", DATE),
    ("period_type", TEXT),
    ("order_no", TEXT),
    ("product_order_id", TEXT),
    ("product_order_type", TEXT),
    ("product_id", TEXT),
    ("product_name", TEXT),
    ("merchant_id", TEXT),
    ("merchant_name", TEXT),
    ("purchaser_name", TEXT),
    ("settle_type", TEXT),
    ("settle_basis_date", DATE),
    ("settle_expect_date", DATE),
    ("settle_complete_date", DATE),
    ("tax_return_date", DATE),
    ("commission_basis_amount", MONEY),
    ("commission_type", TEXT),
    ("pay_means_type", TEXT),
    ("commission_amount", MONEY),
    ("maximum_selling_interlock_commission_amount", MONEY),
)

_VAT_CASE_FIELDS = (
    ("settle_basis_date", DATE),
    ("order_id", TEXT),
    ("product_order_id", TEXT),
    ("product_order_type", TEXT),
    ("detail_type", TEXT),
    ("status", TEXT),
    ("product_name", TEXT),
    *((column, MONEY) for _name, column in VAT_AMOUNTS),
    ("merchant_id", TEXT),
    ("merchant_name", TEXT),
)

#: 장부 종류 → 표와 칸. 유형과 검색에 쓰는 칸은 CSV 내려받기와 같아야 화면과 파일이 맞는다.
LEDGER_SPEC = {
    "case": LedgerSpec(
        model=NaverSettleCase,
        fields=_CASE_FIELDS,
        amount_column="settle_expect_amount",
        type_fields=("product_order_type", "settle_type"),
        search_fields=("order_id", "product_order_id", "purchaser_name"),
    ),
    "commission": LedgerSpec(
        model=NaverSettleCommission,
        fields=_COMMISSION_FIELDS,
        amount_column="commission_amount",
        type_fields=("commission_type", "pay_means_type"),
        search_fields=("order_no", "product_order_id"),
    ),
    "vat_case": LedgerSpec(
        model=NaverVatCase,
        fields=_VAT_CASE_FIELDS,
        amount_column="total_sales_amount",
        type_fields=("detail_type", "status"),
        search_fields=("order_id", "product_order_id"),
    ),
}

#: 장부 합계에 붙는 이름.
LEDGER_AMOUNT_LABELS = {
    "case": "정산 예정 금액",
    "commission": "수수료 금액",
    "vat_case": "총매출 금액",
}


def to_decimal(value: Any) -> Decimal:
    """더할 수 있는 Decimal 로 바꾼다. 비었거나 숫자가 아니면 0 이다."""
    if value is None:
        return ZERO
    if isinstance(value, Decimal):
        return value
    try:
        return Decimal(str(value))
    except InvalidOperation:
        return ZERO


def money(value: Any, *, default: int | None = None) -> int | float | None:
    """금액을 화면에 보낼 숫자로 바꾼다. 소수점 아래가 있으면 버리지 않는다.

    Args:
        value: 표에서 읽었거나 더한 금액.
        default: 값이 None 일 때 돌려줄 것. 합계는 0, 행의 칸은 None 을 쓴다.
    """
    if value is None:
        return default
    amount = to_decimal(value)
    return int(amount) if amount == amount.to_integral_value() else float(amount)


def day_text(value: Any) -> str | None:
    """날짜를 `YYYY-MM-DD` 로 바꾼다. 글자로 온 날짜는 앞 열 자만 쓴다."""
    if value is None or value == "":
        return None
    if isinstance(value, datetime.date):
        return value.isoformat()[:10]
    return str(value)[:10]


def mask_account_no(value: Any) -> str:
    """계좌번호를 뒤 네 자리만 남기고 가린다. 네 자리가 안 되면 모두 가리고, 비었으면 빈 글자다."""
    text = "".join(ch for ch in str(value or "") if ch.isalnum())
    if not text:
        return ""
    return "****" + text[-4:] if len(text) >= 4 else "****"
