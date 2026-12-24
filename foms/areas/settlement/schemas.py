"""정산 구역이 주고받는 값의 모양."""

from __future__ import annotations

from typing import Any, Literal, TypedDict

__all__ = [
    "DEPARTMENTS",
    "NAVER_CHANNEL",
    "AgingCode",
    "AgingEntry",
    "AsBillingTotals",
    "BrandSales",
    "ChannelSales",
    "CollectedTotals",
    "CountAmount",
    "CountRevenue",
    "DeductionEntry",
    "DepartmentDeductions",
    "DocSpec",
    "Forecast",
    "ForecastBucket",
    "ForecastTotals",
    "ManagerSales",
    "OrderMoney",
    "PeriodTotals",
    "ProductsReport",
    "ReceiptState",
    "RevenueBucket",
    "SalesTotals",
    "SettlementStatus",
    "StageEntry",
    "Summary",
    "SummaryKpi",
    "SummaryRange",
    "SummaryRow",
]

#: 공제를 물리는 부서의 코드와 이름. 화면도 이 차례로 보여 준다.
DEPARTMENTS: tuple[tuple[str, str], ...] = (
    ("SALES", "영업"),
    ("DRAWING", "도면"),
    ("PRODUCTION", "공장(생산)"),
    ("CONSTRUCTION", "시공팀"),
    ("CUSTOMER", "고객"),
)

#: 네이버로 들어온 주문과 정산에 적힌 채널 값.
NAVER_CHANNEL = "NAVER"

#: 주문 문서에서 남길 자리. 키마다 그 아래에서 남길 자리를 적고, `None` 이면 통째로 남긴다.
DocSpec = dict[str, Any]

#: 공제 한 건의 (부서 코드, 공제한 금액). 금액은 0 이상이다.
DeductionEntry = tuple[str, int]

#: 못 받은 돈이 며칠 밀렸는지 나눈 칸.
AgingCode = Literal["LE7", "D8_30", "D31_60", "D61_90", "D91_PLUS"]

#: 현금영수증 상태. 발행함 · 요청받음 · 없음.
ReceiptState = Literal["issued", "requested", "none"]


class OrderMoney(TypedDict):
    """주문 한 건의 돈. `None` 은 아직 모르는 금액이고 0원과 다르다.

    Attributes:
        shipping_price: 출고가. 할인까지 뺀 값이다.
        deposit: 예약금.
        balance: 아직 받을 돈. 0 아래로 내려가지 않는다.
        overpaid: 출고가보다 더 받은 돈. 출고가를 모르면 0 이다.
    """

    shipping_price: int | None
    deposit: int | None
    balance: int | None
    overpaid: int


class SummaryRow(OrderMoney):
    """요약이 셈에 쓰는 주문 한 건.

    Attributes:
        channel: 들어온 판매 채널. 바깥 채널과 이어지지 않았으면 "일반"이다.
        brand: 매출 비중에서 들어갈 칸.
        manager: 담당자 이름. 모르면 "-" 이다.
        has_as_axis: AS 가 있었던 주문인지.
        day_key: 시공한 날("YYYY-MM-DD"). 모르면 빈 글자다.
        paid: 잔금을 다 받았는지.
        deductions: 취소하지 않은 공제.
        as_billing_paid: 손님에게 받기로 확정한 AS 비용. 확정하지 않았으면 `None` 이다.
        as_billing_kind: AS 비용 표시. 무상이면 `None` 이다.
    """

    status: str
    channel: str
    brand: str
    manager: str
    has_as_axis: bool
    day_key: str
    paid: bool
    settlement_issued: bool
    cash_receipt_state: ReceiptState
    cash_receipt_issued: bool
    deductions: list[DeductionEntry]
    as_billing_paid: int | None
    as_billing_kind: str | None


class SummaryRange(TypedDict):
    """실제로 셈한 기간과 견준 직전 기간."""

    month_from: str
    month_to: str
    granularity: str
    date_from: str
    date_to: str
    prev_date_from: str
    prev_date_to: str


class CountAmount(TypedDict):
    """집 수와 금액."""

    count: int
    amount: int


class CountRevenue(TypedDict):
    """집 수와 매출."""

    count: int
    revenue: int


class SalesTotals(TypedDict):
    """시공을 마친 주문의 매출. 평균은 원 아래를 버린다."""

    revenue: int
    completed_count: int
    avg_shipping_price: int


class CollectedTotals(TypedDict):
    """받은 돈. `collected_approx` 는 예약금과 받은 잔금을 더한 값이다."""

    collected_deposit: int
    collected_balance: int
    collected_approx: int
    overpaid_total: int


class SummaryKpi(SalesTotals, CollectedTotals):
    """맨 위 숫자 칸. 못 받은 돈만 기간과 상관없이 전체를 센다."""

    receivable_total: int
    receivable_count: int


class PeriodTotals(SalesTotals, CollectedTotals):
    """견줄 직전 기간의 합계."""

    deduction_total: int


class RevenueBucket(CountRevenue):
    """매출 그래프의 한 칸."""

    key: str
    label: str


class AgingEntry(CountAmount):
    """못 받은 돈이 밀린 기간 한 칸."""

    bucket: AgingCode
    label: str


class ChannelSales(CountRevenue):
    """판매 채널 하나의 매출."""

    channel: str


class ManagerSales(CountRevenue):
    """담당자 한 사람의 매출."""

    manager: str


class DepartmentDeductions(CountAmount):
    """부서 하나에 물린 공제."""

    department: str
    label: str


class AsBillingTotals(TypedDict):
    """AS 가 있었던 주문을 비용을 받는지에 따라 나눈 수."""

    as_total_count: int
    as_billing_paid_count: int
    as_billing_paid_amount: int
    as_billing_free_count: int
    as_billing_undecided_count: int


class SettlementStatus(AsBillingTotals):
    """공제 · 현금영수증 · AS 비용이 어디까지 처리됐는지."""

    issued_count: int
    pending_count: int
    cash_receipt_requested: int
    cash_receipt_issued: int
    deductions_by_department: list[DepartmentDeductions]


class StageEntry(CountAmount):
    """아직 끝나지 않은 진행 단계 하나."""

    stage: str
    label: str


class ForecastTotals(TypedDict):
    """예상 매출과 실제 매출의 합계."""

    expected_revenue: int
    expected_count: int
    actual_revenue: int
    actual_count: int


class ForecastBucket(TypedDict):
    """예상 매출 그래프의 한 칸."""

    key: str
    label: str
    expected: int
    expected_count: int
    actual: int
    actual_count: int


class Forecast(ForecastTotals):
    """예상 매출. `expected_unpriced_count` 는 출고가를 몰라 0원으로 센 집 수다."""

    expected_unpriced_count: int
    prev: ForecastTotals
    buckets: list[ForecastBucket]


class BrandSales(ForecastTotals):
    """매출 비중의 한 칸. `naver_` 로 시작하는 값은 그 가운데 네이버 주문의 몫이다."""

    channel: str
    label: str
    naver_expected_revenue: int
    naver_expected_count: int
    naver_actual_revenue: int
    naver_actual_count: int


class Summary(TypedDict):
    """요약 · 분석 탭이 읽는 답. 담당자별 매출은 볼 수 있는 사람에게만 보낸다."""

    range: SummaryRange
    kpi: SummaryKpi
    buckets: list[RevenueBucket]
    prev_buckets: list[RevenueBucket]
    prev_totals: PeriodTotals
    aging: list[AgingEntry]
    aging_unknown: CountAmount
    channels: list[ChannelSales]
    managers: list[ManagerSales]
    managers_total: CountRevenue
    settlement_status: SettlementStatus
    stages: list[StageEntry]
    unknown_completion: CountAmount
    forecast: Forecast
    brand_channels: list[BrandSales]


class ProductsReport(TypedDict):
    """'제품별' 탭의 답. 열쇠 차례가 화면과의 약속이다.

    Attributes:
        range: 조회 기간의 `date_from` · `date_to`.
        families: 제품군 (`code`, `label`). 화면에 보이는 차례다.
        series: 시리즈 (`code`, `label`). 화면에 보이는 차례다.
        period: 제품군마다 조회 기간의 예상 · 실제 매출, 품목 수, 주문 수, 채널과 시리즈별 몫.
        trend: 끝 달까지 열두 달(`months`)과 달 · 제품군별 예상 · 실제(`by_month`).
        selected_months: 조회 기간이 걸친 달.
        top_names: 제품군마다 [제품명, 건수].
        unmapped_top: '기타'로 간 [제품명, 건수, 품목 금액 합].
        coverage: 품목 수, '기타' 품목 수, '기타' 예상 매출의 몫.
        allocation_check: 조회 기간의 주문 수, 출고가 합, 품목 금액 합.
    """

    range: dict[str, str]
    families: list[dict[str, str]]
    series: list[dict[str, str]]
    period: dict[str, dict[str, Any]]
    trend: dict[str, Any]
    selected_months: list[str]
    top_names: dict[str, list[list[Any]]]
    unmapped_top: list[list[Any]]
    coverage: dict[str, Any]
    allocation_check: dict[str, int]
