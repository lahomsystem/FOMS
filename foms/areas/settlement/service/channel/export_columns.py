"""회계 프로그램에 넣는 네이버 정산 파일의 종류와, 종류마다 싣는 칸.

회계 프로그램이 칸의 차례를 기억하므로 차례와 머리글을 바꾸지 않는다. 화면에 보이는 칸은
`columns.py` 에 따로 있다. 이쪽은 표에 담긴 칸을 빠짐없이 싣는다.
"""

from __future__ import annotations

from foms.areas.settlement.service.channel.columns import DATE, INT, MONEY, TEXT

__all__ = [
    "ACCOUNT",
    "ALL_EXPORT_KINDS",
    "BOOL",
    "CSV_COLUMNS",
    "ENUM",
    "ENUM_LABEL",
    "EXPORT_KINDS",
    "SHEET_COLUMNS",
    "SHEET_KINDS",
    "ExportColumn",
]

#: (머리글, 표의 칸 이름, 값의 갈래)
ExportColumn = tuple[str, str, str]

#: 화면에는 없고 파일에만 있는 값의 갈래. 코드 값, 그 코드의 한글 이름, 가려서 싣는 계좌번호.
BOOL, ENUM, ENUM_LABEL, ACCOUNT = "bool", "enum", "enum_label", "account"

#: 표를 그대로 옮긴 파일과, 회계팀이 내는 일곱 칸짜리 표.
EXPORT_KINDS = ("settle_daily", "settle_case", "commission", "vat_daily", "vat_case")
SHEET_KINDS = ("settle_case_sheet",)
ALL_EXPORT_KINDS = EXPORT_KINDS + SHEET_KINDS

_ORDER_NUMBERS: tuple[ExportColumn, ...] = (
    ("주문번호(orderId)", "order_id", TEXT),
    ("상품주문번호(productOrderId)", "product_order_id", TEXT),
    ("정산 대상 구분(productOrderType)", "product_order_type", ENUM),
    ("정산 대상 구분명", "product_order_type", ENUM_LABEL),
)

_VAT_AMOUNTS: tuple[ExportColumn, ...] = (
    ("총 매출 금액", "total_sales_amount", MONEY),
    ("과세 매출 금액", "taxation_sales_amount", MONEY),
    ("면세 매출 금액", "tax_exemption_sales_amount", MONEY),
    ("신용카드 결제 금액", "credit_card_amount", MONEY),
    ("현금영수증 소득공제 금액", "cash_income_deduction_amount", MONEY),
    ("현금영수증 지출증빙 금액", "cash_outgoing_evidence_amount", MONEY),
    ("현금영수증 발행제외 금액", "cash_exclusion_issuance_amount", MONEY),
    ("기타 금액", "other_amount", MONEY),
)

_SETTLE_DAILY: tuple[ExportColumn, ...] = (
    ("정산 기준 시작일", "settle_basis_start_date", DATE),
    ("정산 기준 종료일", "settle_basis_end_date", DATE),
    ("정산 예정일", "settle_expect_date", DATE),
    ("정산 완료일", "settle_complete_date", DATE),
    ("정산 금액", "settle_amount", MONEY),
    ("결제 정산 금액", "pay_settle_amount", MONEY),
    ("수수료 정산 합계", "commission_settle_amount", MONEY),
    ("혜택 정산 금액", "benefit_settle_amount", MONEY),
    ("공제 환급 합계", "deduction_restore_settle_amount", MONEY),
    ("지급 보류 금액", "pay_holdback_amount", MONEY),
    ("마이너스 충전금 상계", "minus_charge_amount", MONEY),
    ("차액 정산 금액", "difference_settle_amount", MONEY),
    ("반품안심케어 정산 금액", "return_care_settle_amount", MONEY),
    ("일반정산 금액", "normal_settle_amount", MONEY),
    ("빠른정산 금액", "quick_settle_amount", MONEY),
    ("우대 수수료 환급", "preferential_commission_amount", MONEY),
    ("한도 보류 금액", "settlement_limit_amount", MONEY),
    ("정산 방식(settleMethodType)", "settle_method_type", ENUM),
    ("정산 방식명", "settle_method_type", ENUM_LABEL),
    ("은행(bankType)", "bank_type", ENUM),
    ("은행명", "bank_type", ENUM_LABEL),
    ("예금주명", "depositor_name", TEXT),
    ("계좌번호(마스킹)", "account_no", ACCOUNT),
    ("가맹점 ID", "merchant_id", TEXT),
    ("가맹점명", "merchant_name", TEXT),
)

_SETTLE_CASE: tuple[ExportColumn, ...] = (
    ("조회일", "search_date", DATE),
    ("조회 기준(periodType)", "period_type", ENUM),
    ("조회 기준명", "period_type", ENUM_LABEL),
    ("정산 기준일", "settle_basis_date", DATE),
    ("정산 예정일", "settle_expect_date", DATE),
    ("정산 완료일", "settle_complete_date", DATE),
    ("결제일", "pay_date", DATE),
    *_ORDER_NUMBERS,
    ("정산 구분(settleType)", "settle_type", ENUM),
    ("정산 구분명", "settle_type", ENUM_LABEL),
    ("상품번호", "product_id", TEXT),
    ("상품명", "product_name", TEXT),
    ("구매자명", "purchaser_name", TEXT),
    ("결제 정산 금액", "pay_settle_amount", MONEY),
    ("네이버페이 수수료 합계", "total_pay_commission_amount", MONEY),
    ("무이자 할부 수수료", "free_installment_commission_amount", MONEY),
    ("매출 연동 수수료", "selling_interlock_commission_amount", MONEY),
    ("혜택 정산 금액", "benefit_settle_amount", MONEY),
    ("정산 예정 금액", "settle_expect_amount", MONEY),
    ("가맹점 ID", "merchant_id", TEXT),
    ("가맹점명", "merchant_name", TEXT),
    ("계약번호", "contract_no", TEXT),
    ("FOMS 주문 ID", "foms_order_id", INT),
    ("FOMS 연동 링크 ID", "link_id", INT),
    ("주문 매칭 상태", "match_status", TEXT),
)

_COMMISSION: tuple[ExportColumn, ...] = (
    ("조회일", "search_date", DATE),
    ("조회 기준(periodType)", "period_type", ENUM),
    ("조회 기준명", "period_type", ENUM_LABEL),
    ("주문번호(orderNo)", "order_no", TEXT),
    ("상품주문번호(productOrderId)", "product_order_id", TEXT),
    ("정산 대상 구분(productOrderType)", "product_order_type", ENUM),
    ("정산 대상 구분명", "product_order_type", ENUM_LABEL),
    ("상품번호", "product_id", TEXT),
    ("상품명", "product_name", TEXT),
    ("가맹점 ID", "merchant_id", TEXT),
    ("가맹점명", "merchant_name", TEXT),
    ("구매자명", "purchaser_name", TEXT),
    ("정산 구분(settleType)", "settle_type", ENUM),
    ("정산 구분명", "settle_type", ENUM_LABEL),
    ("정산 기준일", "settle_basis_date", DATE),
    ("정산 예정일", "settle_expect_date", DATE),
    ("정산 완료일", "settle_complete_date", DATE),
    ("세금 신고 기준일", "tax_return_date", DATE),
    ("수수료 기준 금액", "commission_basis_amount", MONEY),
    ("수수료 유형(commissionType)", "commission_type", ENUM),
    ("수수료 유형명", "commission_type", ENUM_LABEL),
    ("결제 수단(payMeansType)", "pay_means_type", ENUM),
    ("결제 수단명", "pay_means_type", ENUM_LABEL),
    ("수수료 금액", "commission_amount", MONEY),
    ("매출 연동 수수료 상한", "maximum_selling_interlock_commission_amount", MONEY),
)

_VAT_DAILY: tuple[ExportColumn, ...] = (
    ("정산 기준일", "settle_basis_date", DATE),
    *_VAT_AMOUNTS,
    ("가맹점 ID", "merchant_id", TEXT),
    ("가맹점명", "merchant_name", TEXT),
    ("확정 여부", "is_final", BOOL),
)

_VAT_CASE: tuple[ExportColumn, ...] = (
    ("정산 기준일", "settle_basis_date", DATE),
    *_ORDER_NUMBERS,
    ("부가세 상세 유형(detailType)", "detail_type", ENUM),
    ("부가세 상세 유형명", "detail_type", ENUM_LABEL),
    ("증빙 상태(status)", "status", ENUM),
    ("증빙 상태명", "status", ENUM_LABEL),
    ("상품명", "product_name", TEXT),
    *_VAT_AMOUNTS,
    ("가맹점 ID", "merchant_id", TEXT),
    ("가맹점명", "merchant_name", TEXT),
)

#: 회계팀이 쓰는 표의 머리글이라 네이버가 부르는 이름과 다르다.
_SETTLE_CASE_SHEET: tuple[ExportColumn, ...] = (
    ("구매자명", "purchaser_name", TEXT),
    ("결제일", "pay_date", DATE),
    ("정산완료일", "settle_complete_date", DATE),
    ("정산기준금액", "pay_settle_amount", MONEY),
    ("Npay 수수료", "total_pay_commission_amount", MONEY),
    ("매출 연동 수수료 합계", "selling_interlock_commission_amount", MONEY),
    ("정산예정금액", "settle_expect_amount", MONEY),
)

CSV_COLUMNS = {
    "settle_daily": _SETTLE_DAILY,
    "settle_case": _SETTLE_CASE,
    "commission": _COMMISSION,
    "vat_daily": _VAT_DAILY,
    "vat_case": _VAT_CASE,
}
SHEET_COLUMNS = {"settle_case_sheet": _SETTLE_CASE_SHEET}
