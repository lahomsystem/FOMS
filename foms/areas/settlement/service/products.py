"""제품군 · 시리즈별 매출 집계.

시공일이 조회 기간에 드는 주문의 출고가를 품목 금액에 견주어 나누고, 제품군과 시리즈 칸에 쌓는다.
추이는 기간의 끝 달까지 열두 달이다. '예상'은 모든 주문이고 '실적'은 시공을 마친 주문만이다.
"""

from __future__ import annotations

import datetime
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy.orm import Session, scoped_session

from foms.areas.settlement.queries.orders import DEFAULT_CHANNEL
from foms.areas.settlement.queries.products import fetch_product_orders
from foms.areas.settlement.schemas import ProductsReport
from foms.areas.settlement.service.order_money import (
    BRAND_OWN,
    NAVER_CHANNEL,
    brand_channel_of,
    completion_date_of,
    completion_day_key,
)
from foms.areas.settlement.service.period import (
    month_bounds,
    month_keys,
    parse_day_range,
    recent_month_keys,
)
from foms.areas.settlement.service.product_rules import (
    FAMILIES,
    FAMILY_CODES,
    family,
    series,
    series_codes,
    series_list,
)
from foms.core.clock import get_today_kst
from foms.core.order_doc import item_price, read_doc, shipping_price
from foms.services.orders.erp_policy_constants import ORDER_SETTLEMENT_ALERT_TARGET_STATUSES

__all__ = ["aggregate_products", "allocate"]

_TREND_MONTHS = 12
_TOP_NAMES_LIMIT = 8
_UNMAPPED_LIMIT = 30

#: 품목 줄 하나. (제품군, 시리즈, 품목 금액, 나눠 받은 출고가, 제품명). 품목이 없는 주문은 이름이 `None`.
_Line = tuple[str, str, int, int, str | None]


@dataclass
class _Tally:
    """주문을 한 건씩 더해 가는 그릇."""

    period: dict[str, dict[str, Any]]
    by_month: dict[str, dict[str, dict[str, int]]]
    names: defaultdict[str, Counter] = field(default_factory=lambda: defaultdict(Counter))
    other_amounts: Counter = field(default_factory=Counter)
    check: dict[str, int] = field(
        default_factory=lambda: {"orders": 0, "sum_shipping": 0, "sum_raw_items": 0})
    items_total: int = 0
    items_other: int = 0


def allocate(total: int, weights: list[int]) -> list[int] | None:
    """`total` 원을 `weights` 비율로 나눈다. 비율의 합이 0 이하면 `None` 이다.

    1원 아래를 버리고 남은 돈은 버린 몫이 큰 자리부터 1원씩 준다. 같으면 앞자리가 먼저다.
    """
    weight_sum = sum(weights)
    if weight_sum <= 0:
        return None
    shares = [total * weight // weight_sum for weight in weights]
    remainder = total - sum(shares)
    order = sorted(range(len(weights)), key=lambda i: -((total * weights[i]) % weight_sum))
    for index in order[:remainder]:
        shares[index] += 1
    return shares


def _order_lines(doc: dict[str, Any], shipping: int) -> tuple[int, list[_Line]]:
    """주문의 (품목 금액 합, 품목 줄들). 품목이 없으면 출고가를 통째로 '미입력' 한 줄에 둔다."""
    items = doc.get("items")
    if not isinstance(items, list) or not items:
        return 0, [("PLACEHOLDER", series(None), 0, shipping, None)]
    parsed = [
        (str(item.get("product_name") or "") if isinstance(item, dict) else "", item_price(item))
        for item in items
    ]
    prices = [price for _, price in parsed]
    # 품목 금액이 모두 비면 나눌 비율이 없으므로 첫 품목에 다 준다.
    shares = allocate(shipping, prices) or [shipping] + [0] * (len(parsed) - 1)
    lines = [(family(name), series(name), price, shares[index], name)
             for index, (name, price) in enumerate(parsed)]
    return sum(prices), lines


def _blank_entry() -> dict[str, Any]:
    """제품군 한 칸. 시리즈는 모두 0 으로 둔다."""
    return {
        "expected": 0, "expected_raw": 0, "expected_items": 0, "expected_orders": 0,
        "actual": 0, "actual_raw": 0, "actual_items": 0, "actual_orders": 0,
        "general": {"expected": 0, "actual": 0},
        "lahom": {"expected": 0, "actual": 0},  # noqa: FOMS1 — 화면이 읽는 열쇠
        "naver": {"expected": 0, "actual": 0},
        "series": {code: {"expected": 0, "actual": 0, "expected_items": 0, "actual_items": 0}
                   for code in series_codes()},
    }


def _new_tally(trend_months: list[str]) -> _Tally:
    return _Tally(
        period={code: _blank_entry() for code in FAMILY_CODES},
        by_month={month: {code: {"expected": 0, "actual": 0} for code in FAMILY_CODES}
                  for month in trend_months},
    )


def _resolve_range(date_from: Any, date_to: Any) -> tuple[datetime.date, datetime.date]:
    """조회 기간. 둘 다 비면 이번 달이고, 그 밖에는 둘 다 있어야 한다.

    Raises:
        ValueError: 한쪽만 있거나 날짜가 틀렸다.
    """
    if date_from is None and date_to is None:
        return month_bounds(get_today_kst())
    return parse_day_range(date_from, date_to)


def _add_period(
    entry: dict[str, Any], line: _Line, *, done: bool, brand_key: str, naver: bool
) -> None:
    """제품군 칸에 품목 줄 하나를 더한다. 주문 수는 부른 쪽이 센다."""
    _family, series_code, price, revenue, name = line
    is_item = int(name is not None)
    bucket = entry["series"][series_code]
    for key in ("expected", "actual") if done else ("expected",):
        entry[key] += revenue
        entry[f"{key}_raw"] += price
        entry[f"{key}_items"] += is_item
        entry[brand_key][key] += revenue
        if naver:
            entry["naver"][key] += revenue
        bucket[key] += revenue
        bucket[f"{key}_items"] += is_item


def _add_trend(cells: dict[str, dict[str, int]], lines: list[_Line], done: bool) -> None:
    """추이의 한 달 칸에 주문 한 건을 더한다."""
    for line in lines:
        cell = cells[line[0]]
        cell["expected"] += line[3]
        if done:
            cell["actual"] += line[3]


def _add_name(tally: _Tally, line: _Line) -> None:
    """품목 수와 제품명 건수를 센다. 품목 없는 주문의 줄은 세지 않는다."""
    family_code, _series, price, _revenue, name = line
    if name is None:
        return
    label = name.strip()
    tally.names[family_code][label] += 1
    tally.items_total += 1
    if family_code == "OTHER":
        tally.items_other += 1
        tally.other_amounts[label] += price


def _add_in_range(
    tally: _Tally, lines: list[_Line], *, done: bool, brand_key: str, naver: bool
) -> None:
    """조회 기간에 든 주문 한 건을 더한다. 주문 수는 제품군마다 한 번만 센다."""
    for line in lines:
        _add_period(tally.period[line[0]], line, done=done, brand_key=brand_key, naver=naver)
        _add_name(tally, line)
    for family_code in {line[0] for line in lines}:
        tally.period[family_code]["expected_orders"] += 1
        if done:
            tally.period[family_code]["actual_orders"] += 1


def _add_order(
    tally: _Tally, row: Any, channels: dict[int, str], span: tuple[str, str]
) -> None:
    """주문 한 줄을 읽어 추이와 조회 기간에 더한다. 둘 다 아니면 지나간다."""
    doc = read_doc(row.structured_data)
    day = completion_day_key(completion_date_of(doc))
    in_range = bool(day) and span[0] <= day <= span[1]
    month = day[:7]
    if not in_range and month not in tally.by_month:
        return
    done = row.status in ORDER_SETTLEMENT_ALERT_TARGET_STATUSES
    channel = channels.get(int(row.id), DEFAULT_CHANNEL)
    shipping = shipping_price(doc)
    shipping = shipping if isinstance(shipping, int) else 0
    raw_sum, lines = _order_lines(doc, shipping)
    if month in tally.by_month:
        _add_trend(tally.by_month[month], lines, done)
    if not in_range:
        return
    tally.check["orders"] += 1
    tally.check["sum_shipping"] += shipping
    tally.check["sum_raw_items"] += raw_sum
    brand_key = "general"
    if brand_channel_of(doc, channel) == BRAND_OWN:
        brand_key = "lahom"  # noqa: FOMS1 — 화면이 읽는 열쇠
    _add_in_range(tally, lines, done=done, brand_key=brand_key, naver=channel == NAVER_CHANNEL)


def _ranked(counter: Counter) -> list[tuple[str, int]]:
    """건수가 많은 차례, 같으면 이름 차례."""
    return sorted(counter.items(), key=lambda pair: (-pair[1], pair[0]))


def _name_tables(tally: _Tally) -> dict[str, Any]:
    """제품군마다 많이 나온 제품명, 그리고 어디에도 못 넣은 제품명."""
    return {
        "top_names": {
            code: [[label, count] for label, count in _ranked(tally.names[code])[:_TOP_NAMES_LIMIT]]
            for code in FAMILY_CODES},
        "unmapped_top": [
            [label, count, tally.other_amounts[label]]
            for label, count in _ranked(tally.names["OTHER"])[:_UNMAPPED_LIMIT]],
    }


def _coverage(tally: _Tally) -> dict[str, Any]:
    """제품군을 얼마나 알아냈는가. 비율은 '기타' 예상 매출의 몫이다."""
    total_expected = sum(entry["expected"] for entry in tally.period.values())
    share = round(tally.period["OTHER"]["expected"] / total_expected, 5) if total_expected else 0.0
    return {"items_total": tally.items_total, "items_other": tally.items_other,
            "revenue_other_share": share}


def aggregate_products(
    db: Session | scoped_session,
    *,
    date_from: str | None = None,
    date_to: str | None = None,
    partner_org: str = "",
) -> ProductsReport:
    """'제품별' 탭의 답을 만든다. 답의 열쇠 차례까지 화면과의 약속이다.

    Args:
        db: DB 세션.
        date_from: 조회 시작일 'YYYY-MM-DD'. 끝날과 함께 비우면 이번 달.
        date_to: 조회 끝날 'YYYY-MM-DD'.
        partner_org: 적으면 그 협력사 주문만.

    Raises:
        ValueError: 기간이 틀렸다. 글은 화면이 그대로 보여 준다.
    """
    start, end = _resolve_range(date_from, date_to)
    span = (start.isoformat(), end.isoformat())
    trend_months = recent_month_keys(end, _TREND_MONTHS)
    tally = _new_tally(trend_months)
    channels, rows = fetch_product_orders(db, partner_org)
    for row in rows:
        _add_order(tally, row, channels, span)
    return {
        "range": {"date_from": span[0], "date_to": span[1]},
        "families": [{"code": code, "label": label} for code, label in FAMILIES],
        "series": [{"code": code, "label": label} for code, label in series_list()],
        "period": tally.period,
        "trend": {"months": trend_months, "by_month": tally.by_month},
        "selected_months": month_keys(start, end),
        **_name_tables(tally),
        "coverage": _coverage(tally),
        "allocation_check": tally.check,
    }
