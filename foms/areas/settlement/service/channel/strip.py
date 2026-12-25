"""네이버 정산의 큰 숫자를 셈하고, 요약 탭에 놓는 한 줄짜리 띠를 만든다.

탭 전체를 만드는 `dashboard` 도 여기 셈을 쓰므로 띠와 탭의 숫자는 늘 같다.
"""

from __future__ import annotations

import datetime
from collections.abc import Mapping, Sequence
from decimal import Decimal
from itertools import chain
from typing import Any

from sqlalchemy import Row
from sqlalchemy.orm import Session, scoped_session

from foms.areas.settlement.queries.channel import Span, read_case_groups, read_daily_rows
from foms.areas.settlement.schemas import NAVER_CHANNEL
from foms.areas.settlement.service.channel.columns import (
    BASIS_LABELS,
    DAILY_SUMS,
    DEFAULT_BASIS,
    ZERO,
    money,
    to_decimal,
)
from foms.areas.settlement.service.channel.recon import (
    build_reconcile,
    count_exceptions,
    find_basics,
)
from foms.core.clock import get_today_kst, now_utc_naive, to_utc_naive
from foms.core.settings import saved_setting
from models import NaverSettleDaily

__all__ = [
    "MAX_RANGE_DAYS",
    "STALE_AFTER_HOURS",
    "STRIP_TAB_KEY",
    "build_channel_strip",
    "build_kpi",
    "build_sync",
    "check_range",
    "fold_cases",
    "held_back",
    "previous_month_end",
    "sum_daily",
]

#: 한 번에 볼 수 있는 가장 긴 기간(일).
MAX_RANGE_DAYS = 400

#: 마지막으로 성공한 동기화가 이보다 오래되면 숫자가 오래됐다고 알린다.
#: 동기화는 하루 한 번 돌므로 24시간에 여유 4시간을 더했다.
STALE_AFTER_HOURS = 28

#: 띠에서 '네이버 정산 열기'를 누르면 열리는 탭의 이름.
STRIP_TAB_KEY = "channel"

#: 정산 예정일이 이만큼 지난 날의 금액은 네이버가 더 바꾸지 않는다.
_FINAL_AFTER_DAYS = 30

_SYNC_STATE_KEY = "naver_settle_sync_state"

#: 이어지지 않은 정산을 예정일이 지난 기간으로 나눈 갈래. 화면에 이 차례로 나온다.
_AGING_KEYS = ("lt30", "d30_59", "d60_89", "d90_plus", "future")


def check_range(date_from: datetime.date, date_to: datetime.date) -> None:
    """조회 기간이 거꾸로이거나 너무 길면 화면에 보일 까닭을 담아 ValueError 를 낸다."""
    if date_from > date_to:
        raise ValueError("조회 시작일이 종료일보다 뒤입니다.")
    if (date_to - date_from).days + 1 > MAX_RANGE_DAYS:
        raise ValueError(f"조회 구간은 최대 {MAX_RANGE_DAYS}일입니다.")


def previous_month_end(today: datetime.date) -> datetime.date:
    """지난달 말일. 네이버는 부가세 자료를 지난달 것까지만 준다."""
    return today.replace(day=1) - datetime.timedelta(days=1)


def _hours_since(stamp: Any) -> float | None:
    """저장된 UTC 시각에서 몇 시간이 지났는지. 비었거나 읽을 수 없으면 None 이다."""
    text = str(stamp or "").strip()
    if not text:
        return None
    try:
        parsed = to_utc_naive(datetime.datetime.fromisoformat(text))
    except ValueError:
        return None
    return (now_utc_naive() - parsed).total_seconds() / 3600.0


def build_sync(db: Session | scoped_session, today: datetime.date) -> dict[str, Any]:
    """마지막 동기화가 언제였고 성공했는지, 어느 날짜까지 받아 두었는지 알려 준다.

    한 번도 돌지 않은 것(`never`)과 오래된 것(`stale`)은 다른 일이라 나눠 답한다.
    한 번도 성공한 적이 없으면 오래된 것이 아니라 실패(`failed`)라고만 답한다.
    """
    saved = saved_setting(db, _SYNC_STATE_KEY).value
    state = saved if isinstance(saved, dict) else {}
    never = not state.get("last_run_at")
    status = state.get("last_status") or state.get("status")
    failed = not never and status == "FAILED"
    last_ok_at = state.get("last_ok_at")
    age = _hours_since(last_ok_at)
    too_old = age is None or age > STALE_AFTER_HOURS
    only_failed = failed and not last_ok_at
    return {
        "last_run_at": state.get("last_run_at"),
        "last_ok_at": last_ok_at,
        "status": status,
        "coverage_from": state.get("coverage_from"),
        "coverage_to": state.get("coverage_to"),
        "rolling_days": state.get("rolling_days"),
        "final_before": (today - datetime.timedelta(days=_FINAL_AFTER_DAYS)).isoformat(),
        "vat_available_to": previous_month_end(today).isoformat(),
        "rev": state.get("rev"),
        "stale": not never and not only_failed and too_old,
        "never": never,
        "stale_after_hours": STALE_AFTER_HOURS,
        "last_error": state.get("last_error") or None,
        "failed": failed,
    }


def held_back(row: NaverSettleDaily) -> Decimal:
    """하루의 보류액. 지급 보류와 한도 보류를 더한다."""
    return to_decimal(row.pay_holdback_amount) + to_decimal(row.settlement_limit_amount)


def _method_total(method: str | None) -> str:
    """아직 안 들어온 정산을 입금 방법에 따라 어느 합계에 더할지 고른다.

    네이버는 예정일이 오기 전에는 방법을 비워 보낸다. 모르는 방법도 미정으로 넣어야
    계좌, 충전금, 미정을 더한 값이 예정액과 맞는다.
    """
    names = {"ACCOUNT": "expected_account", "CHARGE_AMT": "expected_charge"}
    return names.get(str(method or "").upper(), "expected_unassigned")


def sum_daily(rows: Sequence[NaverSettleDaily]) -> dict[str, Decimal]:
    """일별 정산을 더해 금액 칸마다, 그리고 받은 돈과 받을 돈으로 나눠 합계를 낸다."""
    names = [name for name, _column in DAILY_SUMS]
    names += ["holdback", "settled", "expected"]
    names += ["expected_account", "expected_charge", "expected_unassigned"]
    totals = dict.fromkeys(names, ZERO)
    for row in rows:
        for name, column in DAILY_SUMS:
            totals[name] += to_decimal(getattr(row, column))
        totals["holdback"] += held_back(row)
        amount = to_decimal(row.settle_amount)
        if row.settle_complete_date is not None:
            totals["settled"] += amount
            continue
        totals["expected"] += amount
        totals[_method_total(row.settle_method_type)] += amount
    return totals


def fold_cases(groups: Sequence[Row[Any]]) -> dict[str, Any]:
    """건별 정산 묶음을 더해 건수, 주문과 이어진 정도, 이어지지 않은 금액을 낸다.

    취소 행의 음수도 그대로 더한다. 한 건도 없는 갈래는 0 으로 둔다.
    """
    counts = ("case_count", "matched", "unmatched", "unmatched_pending", "unmatched_unlinked")
    amounts = ("pay_settle", "unmatched_amount", "unmatched_settled_amount")
    stats: dict[str, Any] = {**dict.fromkeys(counts, 0), **dict.fromkeys(amounts, ZERO)}
    aging = {key: {"count": 0, "amount": ZERO} for key in _AGING_KEYS}
    for status, linked, settled, bucket, count, paid, expected in groups:
        stats["case_count"] += count
        stats["pay_settle"] += to_decimal(paid)
        if status == "MATCHED":
            stats["matched"] += count
        if status != "UNMATCHED":
            continue
        amount = to_decimal(expected)
        stats["unmatched"] += count
        stats["unmatched_pending" if linked else "unmatched_unlinked"] += count
        stats["unmatched_amount"] += amount
        stats["unmatched_settled_amount"] += amount if settled else ZERO
        aging[bucket]["count"] += count
        aging[bucket]["amount"] += amount
    return {**stats, "unmatched_aging": aging}


def build_kpi(totals: Mapping[str, Decimal], cases: Mapping[str, Any]) -> dict[str, Any]:
    """탭 위쪽의 큰 숫자를 만든다. 비율은 나눌 값이 0 이면 0% 가 아니라 None 이다.

    Args:
        totals: `sum_daily` 의 합계.
        cases: `fold_cases` 의 통계.
    """
    paid = totals["pay_settle"]
    orders = cases["matched"] + cases["unmatched"]
    aging = {
        key: {"count": slot["count"], "amount": money(slot["amount"])}
        for key, slot in cases["unmatched_aging"].items()
    }
    return {
        "settled_amount": money(totals["settled"]),
        "expected_amount": money(totals["expected"]),
        "expected_account_amount": money(totals["expected_account"]),
        "expected_charge_amount": money(totals["expected_charge"]),
        "commission_total": money(totals["commission"]),
        # 수수료는 음수로 들어오므로 비율은 크기로 낸다.
        "commission_rate": float(abs(totals["commission"]) / paid) if paid else None,
        "holdback_amount": money(totals["holdback"]),
        "match_rate": cases["matched"] / orders if orders else None,
        "unmatched_count": cases["unmatched"],
        "unmatched_pending_count": cases["unmatched_pending"],
        "unmatched_unlinked_count": cases["unmatched_unlinked"],
        "unmatched_amount": money(cases["unmatched_amount"]),
        "unmatched_settled_amount": money(cases["unmatched_settled_amount"]),
        "unmatched_aging": aging,
        "expected_unassigned_amount": money(totals["expected_unassigned"]),
        "case_count": cases["case_count"],
    }


def build_channel_strip(
    db: Session | scoped_session,
    *,
    channel: str = NAVER_CHANNEL,
    date_from: datetime.date,
    date_to: datetime.date,
    today: datetime.date | None = None,
) -> dict[str, Any]:
    """요약 탭의 네이버 정산 띠 한 줄을 만든다. DB 는 네 번만 읽는다.

    출고가와 다른 주문은 주문까지 읽어야 알 수 있어서 띠의 건수에는 넣지 않는다.

    Raises:
        ValueError: 기간이 거꾸로이거나 너무 길 때.
    """
    check_range(date_from, date_to)
    today = today or get_today_kst()
    span = Span(channel, date_from, date_to)
    rows = read_daily_rows(db, span)
    totals, cases = sum_daily(rows), fold_cases(read_case_groups(db, span, today))
    kpi = build_kpi(totals, cases)
    basics = find_basics(db, channel, rows, build_reconcile(totals, cases), today)
    return {
        "channel": channel,
        "basis": DEFAULT_BASIS,
        "basis_label": BASIS_LABELS[DEFAULT_BASIS],
        "range": {"from": date_from.isoformat(), "to": date_to.isoformat()},
        "sync": build_sync(db, today),
        "strip": {
            "settled_amount": kpi["settled_amount"],
            "expected_amount": kpi["expected_amount"],
            "exception_count": count_exceptions(cases, chain(*basics))["total"],
            "unmatched_count": kpi["unmatched_count"],
            "tab_key": STRIP_TAB_KEY,
        },
    }
