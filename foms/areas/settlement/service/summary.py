"""정산 화면의 요약 · 분석 탭이 보여 주는 숫자를 셈한다.

기간의 매출은 시공을 마친 주문을 시공일로 나누어 센다. 못 받은 돈은 오래 밀린 것일수록 중요하므로
고른 기간과 상관없이 전부 센다.
"""

from __future__ import annotations

import datetime
from collections import Counter
from typing import Any

from sqlalchemy.orm import Session, scoped_session

from foms.areas.settlement.queries.orders import DEFAULT_CHANNEL
from foms.areas.settlement.queries.summary import fetch_stage_orders, fetch_summary_orders
from foms.areas.settlement.schemas import (
    DEPARTMENTS,
    AgingEntry,
    AsBillingTotals,
    ChannelSales,
    CollectedTotals,
    CountAmount,
    CountRevenue,
    ManagerSales,
    PeriodTotals,
    RevenueBucket,
    SalesTotals,
    SettlementStatus,
    StageEntry,
    Summary,
    SummaryKpi,
    SummaryRange,
    SummaryRow,
)
from foms.areas.settlement.service.cash_receipt import receipt_issued, receipt_state
from foms.areas.settlement.service.forecast import (
    Sales,
    brand_sales,
    bucket_key,
    bucket_labels,
    forecast_of,
    group_by,
    revenue_of,
    rows_between,
)
from foms.areas.settlement.service.order_money import (
    AGING_BUCKETS,
    aging_bucket,
    as_billing_paid_amount,
    brand_channel_of,
    completion_date_of,
    completion_day_key,
    deduction_entries,
    is_paid,
    is_receivable,
    manager_display_name,
    order_money,
    valid_deductions,
)
from foms.areas.settlement.service.period import Period, day_to_date, resolve_period
from foms.core.clock import get_today_kst
from foms.core.order_doc import read_doc, shipping_price
from foms.services.as_dashboard_display import as_billing_badge_kind
from foms.services.orders.erp_policy_constants import (
    ORDER_SETTLEMENT_ALERT_TARGET_STATUSES,
    STAGE_LABELS,
)

__all__ = ["summary_row", "summary_totals"]

_GRANULARITIES = ("day", "week", "month")

_NO_MANAGER = "(미지정)"


def summary_totals(
    db: Session | scoped_session,
    *,
    month_from: str | None = None,
    month_to: str | None = None,
    granularity: str = "month",
    date_from: str | None = None,
    date_to: str | None = None,
    partner_org: str = "",
) -> Summary:
    """요약 · 분석 탭의 모든 숫자.

    Args:
        db: DB 세션.
        month_from, month_to: 첫 달과 마지막 달("YYYY-MM"). 날짜가 오면 보지 않는다.
        granularity: 그래프를 나누는 단위.
        date_from, date_to: 첫날과 마지막 날("YYYY-MM-DD").
        partner_org: 발주사 번호. "all" 이면 발주사가 있는 주문 전부, 비어 있으면 모든 주문이다.

    Raises:
        ValueError: 단위나 기간이 틀렸다. 글은 화면이 그대로 보여 준다.
    """
    if granularity not in _GRANULARITIES:
        raise ValueError(f"granularity 는 {'|'.join(_GRANULARITIES)} 중 하나여야 합니다: {granularity!r}")
    period = resolve_period(month_from, month_to, date_from, date_to)
    start, end, prev_start, prev_end = period
    live = [summary_row(order, channel) for order, channel in fetch_summary_orders(db, partner_org)]
    settled = [row for row in live if row["status"] in ORDER_SETTLEMENT_ALERT_TARGET_STATUSES]
    sales = Sales(rows_between(live, start, end), rows_between(settled, start, end))
    previous = Sales(rows_between(live, prev_start, prev_end), rows_between(settled, prev_start, prev_end))
    aging, aging_unknown = _aging(settled, get_today_kst())
    managers = _manager_sales(sales.actual)
    return {
        "range": _range(period, granularity),
        "kpi": _kpi(sales.actual, settled),
        "buckets": _revenue_buckets(sales.actual, start, end, granularity),
        "prev_buckets": _revenue_buckets(previous.actual, prev_start, prev_end, granularity),
        "prev_totals": _period_totals(previous.actual),
        "aging": aging,
        "aging_unknown": aging_unknown,
        "channels": _channel_sales(sales.actual),
        "managers": managers,
        "managers_total": _managers_total(managers),
        "settlement_status": _settlement_status(sales.actual),
        "stages": _stages(fetch_stage_orders(db, partner_org)),
        "unknown_completion": _unknown_completion(settled),
        "forecast": forecast_of(sales, previous, start, end, granularity),
        "brand_channels": brand_sales(sales),
    }


def summary_row(order: Any, channel: str) -> SummaryRow:
    """읽어 온 주문 한 건에서 셈에 쓸 값을 뽑는다."""
    doc = read_doc(order.structured_data)
    shipment = doc.get("shipment")
    as_billing = shipment.get("as_billing") if isinstance(shipment, dict) else None
    return {
        "status": order.status,
        "channel": channel,
        "brand": brand_channel_of(doc, channel),
        "manager": manager_display_name(doc, order.manager_name),
        "has_as_axis": order.as_axis_status is not None,
        "day_key": completion_day_key(completion_date_of(doc)),
        **order_money(doc),
        "paid": is_paid(doc),
        "settlement_issued": bool(valid_deductions(doc)),
        "cash_receipt_state": receipt_state(doc),
        "cash_receipt_issued": receipt_issued(doc),
        "deductions": deduction_entries(doc),
        "as_billing_paid": as_billing_paid_amount(as_billing),
        "as_billing_kind": as_billing_badge_kind(as_billing),
    }


def _range(period: Period, granularity: str) -> SummaryRange:
    start, end, prev_start, prev_end = (day.isoformat() for day in period)
    return {
        "month_from": start[:7],
        "month_to": end[:7],
        "granularity": granularity,
        "date_from": start,
        "date_to": end,
        "prev_date_from": prev_start,
        "prev_date_to": prev_end,
    }


def _kpi(rows: list[SummaryRow], settled: list[SummaryRow]) -> SummaryKpi:
    """맨 위 숫자 칸. `rows` 는 고른 기간의 주문, `settled` 는 기간과 상관없이 시공을 마친 주문 전부다."""
    receivable = _receivable_balances(settled)
    return {
        **_sales_totals(rows),
        "receivable_total": sum(receivable),
        "receivable_count": len(receivable),
        **_collected_totals(rows),
    }


def _period_totals(rows: list[SummaryRow]) -> PeriodTotals:
    return {
        **_sales_totals(rows),
        **_collected_totals(rows),
        "deduction_total": sum(sum(amounts) for amounts in _department_amounts(rows).values()),
    }


def _sales_totals(rows: list[SummaryRow]) -> SalesTotals:
    revenue = revenue_of(rows)
    return {
        "revenue": revenue,
        "completed_count": len(rows),
        "avg_shipping_price": revenue // len(rows) if rows else 0,
    }


def _collected_totals(rows: list[SummaryRow]) -> CollectedTotals:
    """받은 돈. 실제로 들어온 돈을 적는 칸이 없어서, 예약금과 다 받았다고 표시한 잔금으로 어림한다."""
    deposit = sum(row["deposit"] or 0 for row in rows)
    balance = sum(row["balance"] or 0 for row in rows if row["paid"])
    return {
        "collected_deposit": deposit,
        "collected_balance": balance,
        "collected_approx": deposit + balance,
        "overpaid_total": sum(row["overpaid"] for row in rows),
    }


def _receivable_balances(rows: list[SummaryRow]) -> list[int]:
    """받을 돈이 남은 주문의 잔금."""
    return [row["balance"] or 0 for row in rows if _owes(row)]


def _owes(row: SummaryRow) -> bool:
    return is_receivable(paid=row["paid"], balance=row["balance"])


def _aging(rows: list[SummaryRow], today: datetime.date) -> tuple[list[AgingEntry], CountAmount]:
    """못 받은 돈을 시공한 날부터 지난 날수로 나눈다. 시공일을 모르는 주문은 따로 센다."""

    def bucket(row: SummaryRow) -> str:
        day = day_to_date(row["day_key"])
        return aging_bucket((today - day).days) if day else ""

    groups = group_by((row for row in rows if _owes(row)), bucket)
    aging: list[AgingEntry] = [
        {"bucket": code, "label": label, **_owed(groups[code])} for code, label in AGING_BUCKETS
    ]
    return aging, _owed(groups[""])


def _owed(rows: list[SummaryRow]) -> CountAmount:
    return {"count": len(rows), "amount": sum(row["balance"] or 0 for row in rows)}


def _revenue_buckets(
    rows: list[SummaryRow], start: datetime.date, end: datetime.date, granularity: str
) -> list[RevenueBucket]:
    groups = group_by(rows, lambda row: bucket_key(row["day_key"], granularity))
    return [
        {"key": key, "label": label, "revenue": revenue_of(groups[key]), "count": len(groups[key])}
        for key, label in bucket_labels(start, end, granularity).items()
    ]


def _channel_sales(rows: list[SummaryRow]) -> list[ChannelSales]:
    """판매 채널별 매출. "일반"은 주문이 없어도 늘 맨 앞에 낸다."""
    groups = group_by(rows, lambda row: row["channel"])
    names = [DEFAULT_CHANNEL, *sorted(groups.keys() - {DEFAULT_CHANNEL})]
    return [{"channel": name, **_count_revenue(groups[name])} for name in names]


def _count_revenue(rows: list[SummaryRow]) -> CountRevenue:
    return {"count": len(rows), "revenue": revenue_of(rows)}


def _manager_sales(rows: list[SummaryRow]) -> list[ManagerSales]:
    """담당자별 매출을 많은 차례로 낸다. 담당자를 모르는 주문은 맨 끝에 모은다."""
    groups = group_by(rows, lambda row: _manager_key(row["manager"]))
    unassigned = groups.pop("", None)
    managers: list[ManagerSales] = [
        {"manager": _usual_spelling(group), **_count_revenue(group)} for group in groups.values()
    ]
    managers.sort(key=lambda entry: (-entry["revenue"], -entry["count"], entry["manager"]))
    if unassigned:
        managers.append({"manager": _NO_MANAGER, **_count_revenue(unassigned)})
    return managers


def _manager_key(name: str) -> str:
    """영문 이름은 대문자로 적든 소문자로 적든 같은 사람이다. 담당자를 모르면 빈 글자다."""
    key = name.strip().casefold()
    return "" if key == "-" else key


def _usual_spelling(rows: list[SummaryRow]) -> str:
    """같은 사람의 이름을 여러 꼴로 적었으면 가장 많이 쓴 꼴. 수가 같으면 가나다 차례로 앞선 꼴이다."""
    spellings = Counter(row["manager"] for row in rows)
    return min(spellings, key=lambda name: (-spellings[name], name))


def _managers_total(managers: list[ManagerSales]) -> CountRevenue:
    return {
        "count": sum(entry["count"] for entry in managers),
        "revenue": sum(entry["revenue"] for entry in managers),
    }


def _settlement_status(rows: list[SummaryRow]) -> SettlementStatus:
    issued = sum(row["settlement_issued"] for row in rows)
    amounts = _department_amounts(rows)
    return {
        "issued_count": issued,
        "pending_count": len(rows) - issued,
        "cash_receipt_requested": sum(row["cash_receipt_state"] == "requested" for row in rows),
        "cash_receipt_issued": sum(row["cash_receipt_issued"] for row in rows),
        **_as_billing_totals(rows),
        "deductions_by_department": [
            {"department": code, "label": label, "amount": sum(amounts[code]), "count": len(amounts[code])}
            for code, label in DEPARTMENTS
        ],
    }


def _department_amounts(rows: list[SummaryRow]) -> dict[str, list[int]]:
    """부서마다 물린 공제 금액. 부서 목록에 없는 코드로 적힌 공제는 뺀다."""
    amounts: dict[str, list[int]] = {code: [] for code, _ in DEPARTMENTS}
    for row in rows:
        for department, amount in row["deductions"]:
            if department in amounts:
                amounts[department].append(amount)
    return amounts


def _as_billing_totals(rows: list[SummaryRow]) -> AsBillingTotals:
    """AS 비용. 받기로 확정한 주문은 AS 접수 기록이 없어도 AS 주문으로 센다."""
    paid = [row["as_billing_paid"] for row in rows if row["as_billing_paid"] is not None]
    unpaid = [
        row["as_billing_kind"] for row in rows if row["has_as_axis"] and row["as_billing_paid"] is None
    ]
    free = unpaid.count(None)
    return {
        "as_total_count": len(paid) + len(unpaid),
        "as_billing_paid_count": len(paid),
        "as_billing_paid_amount": sum(paid),
        "as_billing_free_count": free,
        "as_billing_undecided_count": len(unpaid) - free,
    }


def _stages(orders: list[Any]) -> list[StageEntry]:
    """진행 단계마다 몇 집, 얼마가 걸려 있는지 일하는 차례로 낸다."""
    groups = group_by(orders, lambda order: str(order.erp_stage_code))
    return [
        {
            "stage": code,
            "label": STAGE_LABELS.get(code, code),
            "count": len(groups[code]),
            "amount": sum(shipping_price(read_doc(order.structured_data)) or 0 for order in groups[code]),
        }
        for code in sorted(groups, key=_stage_order)
    ]


def _stage_order(code: str) -> tuple[int, str]:
    """이름표에 적힌 차례. 이름표에 없는 단계는 그 뒤에 글자 차례로 둔다."""
    known = list(STAGE_LABELS)
    return (known.index(code), "") if code in known else (len(known), code)


def _unknown_completion(rows: list[SummaryRow]) -> CountAmount:
    """시공을 마쳤는데 시공일을 몰라 어느 기간에도 들지 못한 주문."""
    unknown = [row for row in rows if not row["day_key"]]
    return {"count": len(unknown), "amount": revenue_of(unknown)}
