"""예상 매출과, 기간을 날 · 주 · 달 칸으로 나누는 일.

예상 매출은 시공일이 그 기간에 잡힌 모든 주문의 출고가다. 아직 시공하지 않은 주문도 센다.
실제 매출은 그 가운데 시공을 마친 주문의 출고가다.
"""

from __future__ import annotations

import datetime
from collections import defaultdict
from collections.abc import Callable, Iterable
from typing import NamedTuple, TypeVar

from foms.areas.settlement.schemas import (
    NAVER_CHANNEL,
    BrandSales,
    Forecast,
    ForecastBucket,
    ForecastTotals,
    SummaryRow,
)
from foms.areas.settlement.service.order_money import BRAND_GENERAL, BRAND_OWN
from foms.areas.settlement.service.period import week_key
from foms.core.company import current_company

__all__ = [
    "Sales",
    "brand_sales",
    "bucket_key",
    "bucket_labels",
    "forecast_of",
    "group_by",
    "revenue_of",
    "rows_between",
]

Item = TypeVar("Item")


class Sales(NamedTuple):
    """한 기간의 주문. `actual` 은 `expected` 가운데 시공을 마친 주문이다."""

    expected: list[SummaryRow]
    actual: list[SummaryRow]


def rows_between(rows: list[SummaryRow], start: datetime.date, end: datetime.date) -> list[SummaryRow]:
    """시공일이 두 날짜 사이(두 날 포함)인 주문. 시공일을 모르면 빈 글자라 늘 빠진다."""
    first, last = start.isoformat(), end.isoformat()
    return [row for row in rows if first <= row["day_key"] <= last]


def group_by(items: Iterable[Item], key: Callable[[Item], str]) -> defaultdict[str, list[Item]]:
    """`key` 가 같은 것끼리 모은다. 없는 키를 읽으면 빈 목록이다."""
    groups: defaultdict[str, list[Item]] = defaultdict(list)
    for item in items:
        groups[key(item)].append(item)
    return groups


def revenue_of(rows: list[SummaryRow]) -> int:
    """출고가 합계. 출고가를 모르는 주문은 0원으로 센다."""
    return sum(row["shipping_price"] or 0 for row in rows)


def bucket_key(day_key: str, granularity: str) -> str:
    """그날이 들어갈 칸."""
    if granularity == "day":
        return day_key
    if granularity == "week":
        return week_key(day_key)
    return day_key[:7]


def bucket_labels(start: datetime.date, end: datetime.date, granularity: str) -> dict[str, str]:
    """기간에 든 모든 칸과 화면에 보이는 이름을 이른 차례로 낸다. 주문이 없는 칸도 들어 있다."""
    with_year = start.year != end.year
    labels: dict[str, str] = {}
    day = start
    while day <= end:
        key = bucket_key(day.isoformat(), granularity)
        if key not in labels:
            labels[key] = _bucket_label(key, granularity, with_year)
        day += datetime.timedelta(days=1)
    return labels


def _bucket_label(key: str, granularity: str, with_year: bool) -> str:
    """칸 이름. 기간이 두 해에 걸치면 주와 달에는 해를 붙인다. 날에는 늘 붙이지 않는다."""
    month = int(key[5:7])
    if granularity == "day":
        return f"{month}/{int(key[8:10])}"
    year = f"{key[2:4]}년 " if with_year else ""
    if granularity == "week":
        return f"{year}{month}월 {key.rsplit('W', 1)[1]}주"
    return f"{year}{month}월"


def forecast_of(
    sales: Sales, previous: Sales, start: datetime.date, end: datetime.date, granularity: str
) -> Forecast:
    """예상 매출과 실제 매출을 합계 · 직전 기간 · 칸별로 견준다."""
    totals = _totals(sales)
    return {
        "expected_revenue": totals["expected_revenue"],
        "expected_count": totals["expected_count"],
        "expected_unpriced_count": sum(row["shipping_price"] is None for row in sales.expected),
        "actual_revenue": totals["actual_revenue"],
        "actual_count": totals["actual_count"],
        "prev": _totals(previous),
        "buckets": _forecast_buckets(sales, bucket_labels(start, end, granularity), granularity),
    }


def _totals(sales: Sales) -> ForecastTotals:
    return {
        "expected_revenue": revenue_of(sales.expected),
        "expected_count": len(sales.expected),
        "actual_revenue": revenue_of(sales.actual),
        "actual_count": len(sales.actual),
    }


def _forecast_buckets(
    sales: Sales, labels: dict[str, str], granularity: str
) -> list[ForecastBucket]:
    expected, actual = (
        group_by(rows, lambda row: bucket_key(row["day_key"], granularity)) for rows in sales
    )
    return [
        {
            "key": key,
            "label": label,
            "expected": revenue_of(expected[key]),
            "expected_count": len(expected[key]),
            "actual": revenue_of(actual[key]),
            "actual_count": len(actual[key]),
        }
        for key, label in labels.items()
    ]


def brand_sales(sales: Sales) -> list[BrandSales]:
    """매출 비중. 주문이 없어도 두 칸을 늘 낸다."""
    company = current_company()
    return [
        _brand_entry(BRAND_GENERAL, company.other_label, sales),
        _brand_entry(BRAND_OWN, company.brand_label, sales),
    ]


def _brand_entry(brand: str, label: str, sales: Sales) -> BrandSales:
    in_brand = Sales(*([row for row in rows if row["brand"] == brand] for rows in sales))
    naver = _totals(Sales(*([row for row in rows if row["channel"] == NAVER_CHANNEL] for rows in in_brand)))
    return {
        "channel": brand,
        "label": label,
        **_totals(in_brand),
        "naver_expected_revenue": naver["expected_revenue"],
        "naver_expected_count": naver["expected_count"],
        "naver_actual_revenue": naver["actual_revenue"],
        "naver_actual_count": naver["actual_count"],
    }
