"""네이버 정산 응답의 칸과 우리 표의 칸을 잇는 표."""

from __future__ import annotations

from decimal import Decimal
from typing import Optional

#: 정산 동기화 상태(워터마크)를 담는 ``SystemSetting`` 키. 주문 수집 워터마크
#: (``naver_sync_watermark``)·백필 상태(``naver_backfill_state``)와 **다른 행**이다.
SETTING_KEY = "naver_settle_sync_state"

#: 다른 정산 동기화가 돌고 있어 건너뛴 실행의 상태. 이력 행을 만들지 않으므로 DB 상태 집합
#: (``NAVER_SETTLE_RUN_STATUSES``)에는 없고 반환 dict 에만 실린다.
SETTLE_SYNC_SKIPPED_LOCKED = "SKIPPED_LOCKED"
SETTLE_SYNC_SKIPPED_MESSAGE = "이미 다른 곳에서 정산 동기화가 돌고 있어 건너뛰었습니다."

#: 기본 구간: 오늘에서 이만큼 뒤로.
DEFAULT_ROLLING_DAYS = 30

#: 기본 구간: 오늘에서 이만큼 앞으로(정산 예정일은 미래 날짜로 잡힌다).
DEFAULT_FUTURE_DAYS = 14

#: 정산 예정일이 이 일수보다 과거면 네이버가 더 이상 바꾸지 않는다(확정 구간).
FINALIZED_AFTER_DAYS = 30

#: 백필을 쪼개는 창 길이(일). 한 job 안에서 순차로 돈다.
BACKFILL_WINDOW_DAYS = 30

#: ``settle/daily`` 한 번의 ``startDate``~``endDate`` 폭 상한. 네이버는 **1개월 이내**만 받는다
#: (실측 2026-09-02: 44일 창 → 400 ``LocalDatePeriod`` "시작일과 종료일은 1 달 이내여야 합니다",
#: 문서 미기재). 28일이면 2월 포함 어느 달에도 안전하다.
DAILY_RANGE_MAX_DAYS = 28

#: 부가세 확정본을 당길 수 있는 날(익월 이 날 이후). 네이버는 확정 여부를 알려주지
#: 않으므로 우리가 규칙을 정한다(설계 결정, 문서 근거 없음).
VAT_FINAL_DAY = 10

#: 페이지 순회 상한. ``totalPages`` 가 깨져 와도 무한 루프에 빠지지 않게 하는 안전판이다.
MAX_PAGES = 500

#: 매칭 조회를 나누는 크기. SQLite 의 바인딩 변수 상한(999)에 걸리지 않게 한다.
_MATCH_CHUNK = 400

#: ERP 주문에 붙일 수 있는 정산 행의 유형. 배송비·기타비용 행은 붙을 주문이 없다.
MATCHABLE_PRODUCT_ORDER_TYPE = "PROD_ORDER"
_DATE = "date"
_AMOUNT = "amount"
_TEXT = "text"


class SettleSyncQuotaAborted(RuntimeError):
    """쿼터 헤더를 만나 순회를 중단했다(실패가 아니라 정상 중단)."""


DAILY_FIELDS: tuple[tuple[str, str, str], ...] = (
    ("settleBasisStartDate", "settle_basis_start_date", _DATE),
    ("settleBasisEndDate", "settle_basis_end_date", _DATE),
    ("settleExpectDate", "settle_expect_date", _DATE),
    ("settleCompleteDate", "settle_complete_date", _DATE),
    ("settleAmount", "settle_amount", _AMOUNT),
    ("paySettleAmount", "pay_settle_amount", _AMOUNT),
    ("commissionSettleAmount", "commission_settle_amount", _AMOUNT),
    ("benefitSettleAmount", "benefit_settle_amount", _AMOUNT),
    ("deductionRestoreSettleAmount", "deduction_restore_settle_amount", _AMOUNT),
    ("payHoldbackAmount", "pay_holdback_amount", _AMOUNT),
    ("minusChargeAmount", "minus_charge_amount", _AMOUNT),
    ("differenceSettleAmount", "difference_settle_amount", _AMOUNT),
    ("returnCareSettleAmount", "return_care_settle_amount", _AMOUNT),
    ("normalSettleAmount", "normal_settle_amount", _AMOUNT),
    ("quickSettleAmount", "quick_settle_amount", _AMOUNT),
    ("preferentialCommissionAmount", "preferential_commission_amount", _AMOUNT),
    ("settlementLimitAmount", "settlement_limit_amount", _AMOUNT),
    ("settleMethodType", "settle_method_type", _TEXT),
    ("bankType", "bank_type", _TEXT),
    ("depositorName", "depositor_name", _TEXT),
    ("accountNo", "account_no", _TEXT),
    ("merchantId", "merchant_id", _TEXT),
    ("merchantName", "merchant_name", _TEXT),
)

CASE_FIELDS: tuple[tuple[str, str, str], ...] = (
    ("settleBasisDate", "settle_basis_date", _DATE),
    ("settleExpectDate", "settle_expect_date", _DATE),
    ("settleCompleteDate", "settle_complete_date", _DATE),
    ("payDate", "pay_date", _DATE),
    ("orderId", "order_id", _TEXT),
    ("productOrderId", "product_order_id", _TEXT),
    ("productOrderType", "product_order_type", _TEXT),
    ("settleType", "settle_type", _TEXT),
    ("productId", "product_id", _TEXT),
    ("productName", "product_name", _TEXT),
    ("purchaserName", "purchaser_name", _TEXT),
    ("paySettleAmount", "pay_settle_amount", _AMOUNT),
    ("totalPayCommissionAmount", "total_pay_commission_amount", _AMOUNT),
    ("freeInstallmentCommissionAmount", "free_installment_commission_amount", _AMOUNT),
    ("sellingInterlockCommissionAmount", "selling_interlock_commission_amount", _AMOUNT),
    ("benefitSettleAmount", "benefit_settle_amount", _AMOUNT),
    ("settleExpectAmount", "settle_expect_amount", _AMOUNT),
    ("merchantId", "merchant_id", _TEXT),
    ("merchantName", "merchant_name", _TEXT),
    ("contractNo", "contract_no", _TEXT),
)

COMMISSION_FIELDS: tuple[tuple[str, str, str], ...] = (
    # 수수료 상세만 주문번호 키가 ``orderNo`` 다(건별 정산은 ``orderId``). 원문 그대로다.
    ("orderNo", "order_no", _TEXT),
    ("productOrderId", "product_order_id", _TEXT),
    ("productOrderType", "product_order_type", _TEXT),
    ("productId", "product_id", _TEXT),
    ("productName", "product_name", _TEXT),
    ("merchantId", "merchant_id", _TEXT),
    ("merchantName", "merchant_name", _TEXT),
    ("purchaserName", "purchaser_name", _TEXT),
    ("settleType", "settle_type", _TEXT),
    ("settleBasisDate", "settle_basis_date", _DATE),
    ("settleExpectDate", "settle_expect_date", _DATE),
    ("settleCompleteDate", "settle_complete_date", _DATE),
    ("taxReturnDate", "tax_return_date", _DATE),
    ("commissionBasisAmount", "commission_basis_amount", _AMOUNT),
    ("commissionType", "commission_type", _TEXT),
    ("payMeansType", "pay_means_type", _TEXT),
    ("commissionAmount", "commission_amount", _AMOUNT),
    ("maximumSellingInterlockCommissionAmount",
     "maximum_selling_interlock_commission_amount", _AMOUNT),
)

#: 부가세 금액 8종. 원문 대소문자가 우리 규약과 어긋나는 두 개(``cashInComeDeductionAmount``·
#: ``cashOutGoingEvidenceAmount``)는 **여기서만** 편다 — 컬럼명은 snake_case 정본이다.
_VAT_AMOUNT_FIELDS: tuple[tuple[str, str, str], ...] = (
    ("totalSalesAmount", "total_sales_amount", _AMOUNT),
    ("taxationSalesAmount", "taxation_sales_amount", _AMOUNT),
    ("taxExemptionSalesAmount", "tax_exemption_sales_amount", _AMOUNT),
    ("creditCardAmount", "credit_card_amount", _AMOUNT),
    ("cashInComeDeductionAmount", "cash_income_deduction_amount", _AMOUNT),
    ("cashOutGoingEvidenceAmount", "cash_outgoing_evidence_amount", _AMOUNT),
    ("cashExclusionIssuanceAmount", "cash_exclusion_issuance_amount", _AMOUNT),
    ("otherAmount", "other_amount", _AMOUNT),
)

VAT_DAILY_FIELDS: tuple[tuple[str, str, str], ...] = (
    (("settleBasisDate", "settle_basis_date", _DATE),)
    + _VAT_AMOUNT_FIELDS
    + (("merchantId", "merchant_id", _TEXT), ("merchantName", "merchant_name", _TEXT))
)

VAT_CASE_FIELDS: tuple[tuple[str, str, str], ...] = (
    (
        ("settleBasisDate", "settle_basis_date", _DATE),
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

#: 소급 변경 판정에 쓰는 대표 금액 컬럼(테이블마다 하나). 행수만으로는 "금액만 바뀐"
#: 정정을 못 잡고, 전 컬럼을 비교하면 판정이 무거워지기만 한다.
PARTITION_TOTAL_ATTR: dict[str, str] = {
    "naver_settle_daily": "settle_amount",
    "naver_settle_case": "pay_settle_amount",
    "naver_settle_commission": "commission_amount",
    "naver_vat_daily": "total_sales_amount",
    "naver_vat_case": "total_sales_amount",
}
_CENT = Decimal("0.01")


def _q(value: Optional[Decimal]) -> Decimal:
    """금액을 원 단위 소수 2자리로 맞춘다(SQLite 합계의 부동소수 잡음 제거용)."""
    if value is None:
        return Decimal("0.00")
    return Decimal(str(value)).quantize(_CENT)
