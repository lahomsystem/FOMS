"""네이버 정산 응답의 칸과 우리 표의 칸을 잇는 표."""

from __future__ import annotations

from decimal import Decimal
from typing import Optional

#: 정산을 어디까지 받았는지 적는 ``SystemSetting`` 키. 주문 수집(``naver_sync_watermark``)이나
#: 주문 소급 수집(``naver_backfill_state``)과는 따로 적는다.
SETTING_KEY = "naver_settle_sync_state"

#: 다른 정산 동기화가 돌고 있어 건너뛰었다는 상태. 실행 기록을 만들지 않으므로 DB 에 적는 상태
#: (``NAVER_SETTLE_RUN_STATUSES``)에는 없고 돌려주는 dict 에만 담긴다.
SETTLE_SYNC_SKIPPED_LOCKED = "SKIPPED_LOCKED"
SETTLE_SYNC_SKIPPED_MESSAGE = "이미 다른 곳에서 정산 동기화가 돌고 있어 건너뛰었습니다."

#: 따로 정하지 않으면 며칠 전부터 받을지.
DEFAULT_ROLLING_DAYS = 30

#: 며칠 뒤까지 받을지. 정산 예정일은 앞으로 올 날짜로 잡히기 때문이다.
DEFAULT_FUTURE_DAYS = 14

#: 정산 예정일이 이 일수보다 더 지났으면 네이버가 이제 바꾸지 않는 것으로 본다.
FINALIZED_AFTER_DAYS = 30

#: 긴 기간을 며칠씩 나눠 받을지. 나눈 구간은 작업 하나 안에서 차례로 돈다.
BACKFILL_WINDOW_DAYS = 30

#: ``settle/daily`` 를 한 번 부를 때 물을 수 있는 가장 긴 날짜 수. 네이버는 한 달 안쪽만 받고, 넘기면
#: 400 ``LocalDatePeriod`` 를 준다(문서에는 없다). 28일이면 2월에도 넘지 않는다.
DAILY_RANGE_MAX_DAYS = 28

#: 다음 달 며칠부터 지난달 부가세를 확정된 값으로 보고 받을지. 네이버가 확정됐는지 알려 주지 않아
#: 우리가 정한 날이다.
VAT_FINAL_DAY = 10

#: 가장 많이 받을 쪽 수. ``totalPages`` 가 잘못 와도 끝없이 돌지 않게 막는다.
MAX_PAGES = 500

#: 우리 주문과 이을 때 한 번에 조회할 번호 수. SQLite 가 한 번에 받는 값은 999개까지다.
MATCH_CHUNK = 400

#: 우리 주문과 이을 수 있는 정산 줄의 종류. 배송비나 기타 비용 줄은 이을 주문이 없다.
MATCHABLE_PRODUCT_ORDER_TYPE = "PROD_ORDER"
DATE = "date"
AMOUNT = "amount"
_TEXT = "text"


class SettleSyncQuotaAborted(RuntimeError):
    """네이버 호출 한도에 걸려 멈췄다. 오류로 실패한 것과는 다르게 다룬다."""


DAILY_FIELDS: tuple[tuple[str, str, str], ...] = (
    ("settleBasisStartDate", "settle_basis_start_date", DATE),
    ("settleBasisEndDate", "settle_basis_end_date", DATE),
    ("settleExpectDate", "settle_expect_date", DATE),
    ("settleCompleteDate", "settle_complete_date", DATE),
    ("settleAmount", "settle_amount", AMOUNT),
    ("paySettleAmount", "pay_settle_amount", AMOUNT),
    ("commissionSettleAmount", "commission_settle_amount", AMOUNT),
    ("benefitSettleAmount", "benefit_settle_amount", AMOUNT),
    ("deductionRestoreSettleAmount", "deduction_restore_settle_amount", AMOUNT),
    ("payHoldbackAmount", "pay_holdback_amount", AMOUNT),
    ("minusChargeAmount", "minus_charge_amount", AMOUNT),
    ("differenceSettleAmount", "difference_settle_amount", AMOUNT),
    ("returnCareSettleAmount", "return_care_settle_amount", AMOUNT),
    ("normalSettleAmount", "normal_settle_amount", AMOUNT),
    ("quickSettleAmount", "quick_settle_amount", AMOUNT),
    ("preferentialCommissionAmount", "preferential_commission_amount", AMOUNT),
    ("settlementLimitAmount", "settlement_limit_amount", AMOUNT),
    ("settleMethodType", "settle_method_type", _TEXT),
    ("bankType", "bank_type", _TEXT),
    ("depositorName", "depositor_name", _TEXT),
    ("accountNo", "account_no", _TEXT),
    ("merchantId", "merchant_id", _TEXT),
    ("merchantName", "merchant_name", _TEXT),
)

CASE_FIELDS: tuple[tuple[str, str, str], ...] = (
    ("settleBasisDate", "settle_basis_date", DATE),
    ("settleExpectDate", "settle_expect_date", DATE),
    ("settleCompleteDate", "settle_complete_date", DATE),
    ("payDate", "pay_date", DATE),
    ("orderId", "order_id", _TEXT),
    ("productOrderId", "product_order_id", _TEXT),
    ("productOrderType", "product_order_type", _TEXT),
    ("settleType", "settle_type", _TEXT),
    ("productId", "product_id", _TEXT),
    ("productName", "product_name", _TEXT),
    ("purchaserName", "purchaser_name", _TEXT),
    ("paySettleAmount", "pay_settle_amount", AMOUNT),
    ("totalPayCommissionAmount", "total_pay_commission_amount", AMOUNT),
    ("freeInstallmentCommissionAmount", "free_installment_commission_amount", AMOUNT),
    ("sellingInterlockCommissionAmount", "selling_interlock_commission_amount", AMOUNT),
    ("benefitSettleAmount", "benefit_settle_amount", AMOUNT),
    ("settleExpectAmount", "settle_expect_amount", AMOUNT),
    ("merchantId", "merchant_id", _TEXT),
    ("merchantName", "merchant_name", _TEXT),
    ("contractNo", "contract_no", _TEXT),
)

COMMISSION_FIELDS: tuple[tuple[str, str, str], ...] = (
    # 주문번호 칸이 건별 정산은 ``orderId`` 인데 수수료 상세는 ``orderNo`` 로 온다.
    ("orderNo", "order_no", _TEXT),
    ("productOrderId", "product_order_id", _TEXT),
    ("productOrderType", "product_order_type", _TEXT),
    ("productId", "product_id", _TEXT),
    ("productName", "product_name", _TEXT),
    ("merchantId", "merchant_id", _TEXT),
    ("merchantName", "merchant_name", _TEXT),
    ("purchaserName", "purchaser_name", _TEXT),
    ("settleType", "settle_type", _TEXT),
    ("settleBasisDate", "settle_basis_date", DATE),
    ("settleExpectDate", "settle_expect_date", DATE),
    ("settleCompleteDate", "settle_complete_date", DATE),
    ("taxReturnDate", "tax_return_date", DATE),
    ("commissionBasisAmount", "commission_basis_amount", AMOUNT),
    ("commissionType", "commission_type", _TEXT),
    ("payMeansType", "pay_means_type", _TEXT),
    ("commissionAmount", "commission_amount", AMOUNT),
    ("maximumSellingInterlockCommissionAmount",
     "maximum_selling_interlock_commission_amount", AMOUNT),
)

#: 부가세 금액 여덟 가지. ``cashInComeDeductionAmount`` 와 ``cashOutGoingEvidenceAmount`` 는 네이버가
#: 대문자를 이렇게 섞어 보낸다. 우리 칸 이름은 ``cash_income`` · ``cash_outgoing`` 으로 쓴다.
_VAT_AMOUNT_FIELDS: tuple[tuple[str, str, str], ...] = (
    ("totalSalesAmount", "total_sales_amount", AMOUNT),
    ("taxationSalesAmount", "taxation_sales_amount", AMOUNT),
    ("taxExemptionSalesAmount", "tax_exemption_sales_amount", AMOUNT),
    ("creditCardAmount", "credit_card_amount", AMOUNT),
    ("cashInComeDeductionAmount", "cash_income_deduction_amount", AMOUNT),
    ("cashOutGoingEvidenceAmount", "cash_outgoing_evidence_amount", AMOUNT),
    ("cashExclusionIssuanceAmount", "cash_exclusion_issuance_amount", AMOUNT),
    ("otherAmount", "other_amount", AMOUNT),
)

VAT_DAILY_FIELDS: tuple[tuple[str, str, str], ...] = (
    (("settleBasisDate", "settle_basis_date", DATE),)
    + _VAT_AMOUNT_FIELDS
    + (("merchantId", "merchant_id", _TEXT), ("merchantName", "merchant_name", _TEXT))
)

VAT_CASE_FIELDS: tuple[tuple[str, str, str], ...] = (
    (
        ("settleBasisDate", "settle_basis_date", DATE),
        ("orderId", "order_id", _TEXT),
        ("productOrderId", "product_order_id", _TEXT),
        ("productOrderType", "product_order_type", _TEXT),
        ("detailType", "detail_type", _TEXT),
        ("status", "status", _TEXT),
        ("productName", "product_name", _TEXT),
    )
    + _VAT_AMOUNT_FIELDS
    + (("merchantId", "merchant_id", _TEXT), ("merchantName", "merchant_name", _TEXT))
)

#: 소급 변경인지 볼 때 견주는 금액 칸(표마다 하나). 줄 수만 보면 금액만 바뀐 것을 놓치고,
#: 모든 칸을 견주면 느려진다.
PARTITION_TOTAL_ATTR: dict[str, str] = {
    "naver_settle_daily": "settle_amount",
    "naver_settle_case": "pay_settle_amount",
    "naver_settle_commission": "commission_amount",
    "naver_vat_daily": "total_sales_amount",
    "naver_vat_case": "total_sales_amount",
}
_CENT = Decimal("0.01")


def q(value: Optional[Decimal]) -> Decimal:
    """금액을 소수점 아래 두 자리로 맞춘다. SQLite 가 합계를 낼 때 생기는 작은 오차를 없앤다."""
    if value is None:
        return Decimal("0.00")
    return Decimal(str(value)).quantize(_CENT)
