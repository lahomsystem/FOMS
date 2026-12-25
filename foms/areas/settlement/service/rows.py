"""정산 실무 탭의 주문 목록. 거르고, 줄을 세우고, 쪽으로 나눈다."""

from __future__ import annotations

import datetime
import math
from collections.abc import Iterable, Sequence
from typing import Any, Literal

from sqlalchemy.orm import Session, scoped_session

from foms.areas.settlement.queries.channel import read_order_settlements
from foms.areas.settlement.queries.rows import fetch_list_orders
from foms.areas.settlement.schemas import (
    NAVER_CHANNEL,
    AgingOption,
    AgingSummary,
    ListFilters,
    ListPage,
    ListRow,
    ListTotals,
    NaverSettlement,
    SettlementList,
)
from foms.areas.settlement.service.cash_receipt import receipt_state
from foms.areas.settlement.service.order_money import (
    AGING_BUCKETS,
    aging_bucket,
    completion_date_or_none,
    completion_day_key,
    customer_name,
    elapsed_days,
    is_paid,
    is_receivable,
    order_money,
    payment_of,
    valid_deductions,
)
from foms.areas.settlement.service.period import parse_day_range
from foms.core.clock import get_today_kst
from foms.core.order_doc import read_doc

__all__ = [
    "NAVER_SETTLE_PENDING",
    "NAVER_SETTLE_SETTLED",
    "NAVER_SETTLE_UNMATCHED",
    "PER_PAGE",
    "list_row",
    "list_settlement_rows",
    "load_rows",
    "naver_settlements",
]

#: 한 쪽에 보여 주는 줄 수. 이보다 크게 달라고 해도 여기까지만 준다.
PER_PAGE = 60

#: 네이버 정산 칸의 상태. 화면에 보일 글은 화면이 정한다.
NAVER_SETTLE_SETTLED: Literal["SETTLED"] = "SETTLED"
NAVER_SETTLE_PENDING: Literal["PENDING"] = "PENDING"
NAVER_SETTLE_UNMATCHED: Literal["UNMATCHED"] = "UNMATCHED"

#: 화면에 다른 이름으로 보이는 판매 채널. 여기 없는 채널은 저장된 이름 그대로 보인다.
_CHANNEL_LABELS = {NAVER_CHANNEL: "네이버"}

#: 시공한 뒤 지난 날 수로 고르는 기간. "7" 과 "30" 은 그날까지, "31" 은 31일째부터다.
_PERIODS = ("all", "7", "30", "31")
_SETTLEMENTS = ("all", "pending", "issued")

_MoneyField = Literal["shipping_price", "deposit", "balance", "overpaid"]


def list_settlement_rows(
    db: Session | scoped_session,
    *,
    period: str = "all",
    settlement: str = "all",
    channel: str = "all",
    aging: str = "",
    page: int = 1,
    per_page: int = PER_PAGE,
    include_naver_settlement: bool = False,
    date_from: str | None = None,
    date_to: str | None = None,
    partner_org: str = "",
) -> SettlementList:
    """거른 주문 한 쪽과, 거른 주문 전체의 합계.

    Args:
        db: DB 세션.
        period: 시공한 뒤 지난 날 수. "all" · "7" · "30" · "31".
        settlement: 공제를 매겼는지. "all" · "pending"(아직) · "issued"(매김).
        channel: 판매 채널. "all" 이면 가리지 않는다.
        aging: 못 받은 돈이 밀린 기간. 빈 글자면 가리지 않는다.
        page: 볼 쪽. 없는 쪽이면 가장 가까운 쪽을 준다.
        per_page: 한 쪽의 줄 수.
        include_naver_settlement: 줄에 네이버 정산 칸을 넣을지. 볼 수 있는 사람일 때만 넣는다.
        date_from: 시공일이 이날부터인 주문만 고른다("YYYY-MM-DD").
        date_to: 시공일이 이날까지인 주문만 고른다.
        partner_org: 협력사 번호. 빈 글자면 모든 주문을 본다.

    Raises:
        ValueError: 고를 수 없는 값이거나 날짜 구간이 틀렸다.
    """
    filters = _checked_filters(period, settlement, channel, aging, date_from, date_to)
    today = get_today_kst()
    rows = load_rows(db, today, include_naver_settlement=include_naver_settlement, partner_org=partner_org)
    # 밀린 기간을 고르기 전 주문으로 막대를 셈해야, 한 칸을 골라도 나머지 막대가 그대로 있다.
    before_aging = [row for row in rows if _passes(row, filters)]
    matched = sorted((row for row in before_aging if not aging or row["aging"] == aging), key=_sort_key)
    return {
        **_page_of(matched, page, per_page),
        "totals": _totals(matched),
        "filters": filters,
        "aging_options": [AgingOption(code=code, label=label) for code, label in AGING_BUCKETS],
        "aging_summary": _aging_summary(before_aging),
        "as_of": today.isoformat(),
    }


def load_rows(
    db: Session | scoped_session,
    today: datetime.date,
    *,
    include_naver_settlement: bool = False,
    partner_org: str = "",
) -> list[ListRow]:
    """시공을 마친 주문을 모두 줄로 만든다. 주문 수가 늘어도 조회 횟수는 그대로다."""
    orders = fetch_list_orders(db, partner_org)
    settled: dict[int, NaverSettlement] = {}
    if include_naver_settlement:
        settled = naver_settlements(db, [int(order.id) for order, _ in orders])
    return [
        list_row(
            order,
            channel,
            today,
            include_naver_settlement=include_naver_settlement,
            naver_settle=settled.get(int(order.id)),
        )
        for order, channel in orders
    ]


def naver_settlements(db: Session | scoped_session, order_ids: Sequence[int]) -> dict[int, NaverSettlement]:
    """주문마다 붙은 네이버 정산을 하나로 묶는다. 붙은 정산이 없는 주문은 들어 있지 않다.

    한 주문의 정산이 여러 줄이면 하나라도 끝났을 때 끝난 것으로 본다. 금액은 취소로 돌려준 돈이
    음수로 적혀 있어서, 부호 그대로 더해야 맞다.
    """
    return {
        int(order_id): {
            "status": NAVER_SETTLE_PENDING if completed is None else NAVER_SETTLE_SETTLED,
            "settle_expect_date": _day_text(expected),
            "settle_complete_date": _day_text(completed),
            "amount": None if amount is None else int(amount),
            "pay_settle_amount": None if paid is None else int(paid),
        }
        for order_id, completed, expected, amount, paid in read_order_settlements(db, NAVER_CHANNEL, order_ids)
    }


def list_row(
    order: Any,
    channel: str,
    today: datetime.date,
    *,
    include_naver_settlement: bool = False,
    naver_settle: NaverSettlement | None = None,
) -> ListRow:
    """주문 한 건을 화면의 한 줄로 만든다.

    네이버 정산을 볼 수 없는 사람의 줄에는 그 칸을 아예 넣지 않는다. 빈 값으로 보내면 칸이 있다는 것이
    드러난다. 연락처 · 주소 · 현금영수증 번호도 넣지 않는다.
    """
    doc = read_doc(order.structured_data)
    day_key = completion_day_key(completion_date_or_none(doc))
    money = order_money(doc)
    elapsed = elapsed_days(day_key, today)
    paid = is_paid(doc)
    receivable = is_receivable(paid=paid, balance=money["balance"])
    aging = aging_bucket(elapsed) if receivable and elapsed is not None else None
    row: ListRow = {
        "order_id": int(order.id),
        "customer_name": customer_name(doc, order.customer_name),
        "status": order.status,
        "channel": channel,
        "channel_label": _CHANNEL_LABELS.get(channel, channel),
        "completion_date": day_key,
        "shipping_price": money["shipping_price"],
        "deposit": money["deposit"],
        "deposit_confirmed": bool(payment_of(doc).get("deposit_confirmed")),
        "balance": money["balance"],
        "overpaid": money["overpaid"],
        "paid": paid,
        "receivable": receivable,
        "elapsed_days": elapsed,
        "aging": aging or "",
        "aging_label": dict(AGING_BUCKETS)[aging] if aging else "",
        "cash_receipt_state": receipt_state(doc),
        "settlement_issued": bool(valid_deductions(doc)),
    }
    if include_naver_settlement:
        row["naver_settlement"] = _naver_cell(channel, naver_settle)
    return row


def _naver_cell(channel: str, settled: NaverSettlement | None) -> NaverSettlement | None:
    """네이버 정산 칸. 네이버 주문이 아니면 None 이다."""
    if channel != NAVER_CHANNEL:
        return None
    return settled or {
        "status": NAVER_SETTLE_UNMATCHED,
        "settle_expect_date": None,
        "settle_complete_date": None,
        "amount": None,
        "pay_settle_amount": None,
    }


def _day_text(day: datetime.date | None) -> str | None:
    return None if day is None else day.isoformat()


def _checked_filters(
    period: str, settlement: str, channel: str, aging: str, date_from: str | None, date_to: str | None
) -> ListFilters:
    """고른 값을 확인해 필터로 묶는다. 판매 채널은 회사마다 달라서 어떤 글자든 받는다."""
    _check_choice("period 는", period, _PERIODS)
    _check_choice("settlement 는", settlement, _SETTLEMENTS)
    if aging:
        _check_choice("aging 은", aging, tuple(code for code, _ in AGING_BUCKETS))
    first_day, last_day = _day_span(date_from, date_to)
    return {
        "period": period,
        "settlement": settlement,
        "channel": channel,
        "aging": aging,
        "date_from": first_day,
        "date_to": last_day,
    }


def _check_choice(subject: str, value: str, choices: tuple[str, ...]) -> None:
    if value not in choices:
        raise ValueError(f"{subject} {'|'.join(choices)} 중 하나여야 합니다: {value!r}")


def _day_span(date_from: str | None, date_to: str | None) -> tuple[str, str] | tuple[None, None]:
    """고른 날짜 구간의 첫날과 끝날. 둘 다 주지 않았으면 구간을 가리지 않는다."""
    if date_from is None and date_to is None:
        return None, None
    first_day, last_day = parse_day_range(date_from, date_to)
    return first_day.isoformat(), last_day.isoformat()


def _passes(row: ListRow, filters: ListFilters) -> bool:
    """밀린 기간을 뺀 나머지 필터에 모두 맞는 줄인지."""
    wanted = filters["settlement"]
    return (
        _in_span(row["completion_date"], filters["date_from"], filters["date_to"])
        and _in_period(row["elapsed_days"], filters["period"])
        and (wanted == "all" or row["settlement_issued"] == (wanted == "issued"))
        and filters["channel"] in ("all", row["channel"])
    )


def _in_span(day_key: str, first_day: str | None, last_day: str | None) -> bool:
    """시공일이 구간 안인지. 구간을 골랐으면 시공일을 모르는 주문은 빠진다."""
    if first_day is None or last_day is None:
        return True
    return bool(day_key) and first_day <= day_key <= last_day


def _in_period(elapsed: int | None, period: str) -> bool:
    """시공한 뒤 지난 날 수가 기간에 드는지. 시공일을 모르는 주문은 "all" 에서만 보인다."""
    if period == "all":
        return True
    if elapsed is None:
        return False
    return elapsed >= 31 if period == "31" else elapsed <= int(period)


def _sort_key(row: ListRow) -> tuple[bool, bool, int, int]:
    """받을 돈이 있는 주문을 위에, 그 안에서는 시공한 지 오래된 주문을 위에 둔다.

    시공일을 모르는 주문은 저마다의 묶음에서 맨 뒤다. 날 수가 같으면 나중에 들어온 주문이 위다.
    """
    elapsed = row["elapsed_days"]
    return (not row["receivable"], elapsed is None, -(elapsed or 0), -row["order_id"])


def _page_of(rows: list[ListRow], page: int, per_page: int) -> ListPage:
    """한 쪽만 잘라 낸다. 줄이 하나도 없어도 1쪽은 있다."""
    per_page = max(1, min(int(per_page or PER_PAGE), PER_PAGE))
    total_pages = max(1, math.ceil(len(rows) / per_page))
    page = max(1, min(int(page or 1), total_pages))
    start = (page - 1) * per_page
    return {
        "rows": rows[start : start + per_page],
        "page": page,
        "per_page": per_page,
        "total_count": len(rows),
        "total_pages": total_pages,
    }


def _aging_summary(rows: list[ListRow]) -> list[AgingSummary]:
    """밀린 기간마다 못 받은 집 수와 잔금. 한 집도 없는 칸도 0 으로 낸다."""
    summary: list[AgingSummary] = []
    for code, label in AGING_BUCKETS:
        late = [row for row in rows if row["aging"] == code]
        summary.append({"code": code, "label": label, "count": len(late), "amount": _known_sum(late, "balance")})
    return summary


def _totals(rows: list[ListRow]) -> ListTotals:
    """걸러 낸 주문의 합계. 잔금은 아직 못 받은 주문만 더한다(화면의 '미수 잔금 합')."""
    unpaid = [row for row in rows if row["receivable"]]
    return {
        "shipping_price": _known_sum(rows, "shipping_price"),
        "deposit": _known_sum(rows, "deposit"),
        "balance": _known_sum(unpaid, "balance"),
        "overpaid": _known_sum(rows, "overpaid"),
        "receivable_count": len(unpaid),
        "unknown_completion_count": sum(not row["completion_date"] for row in rows),
    }


def _known_sum(rows: Iterable[ListRow], field: _MoneyField) -> int:
    """아는 금액만 더한다."""
    return sum(amount for row in rows if isinstance(amount := row[field], int))
