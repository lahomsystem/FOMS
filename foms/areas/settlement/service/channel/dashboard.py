"""네이버 정산 탭 한 화면에 필요한 것을 한 번에 만든다."""

from __future__ import annotations

import datetime
from collections.abc import Sequence
from decimal import Decimal
from typing import Any

from sqlalchemy.orm import Session, scoped_session

from foms.areas.settlement.queries.channel import (
    Span,
    read_case_groups,
    read_commission_types,
    read_daily_rows,
    read_holdback_sums,
    read_interlock_cap,
    read_interlock_charged,
    read_vat_days,
)
from foms.areas.settlement.schemas import NAVER_CHANNEL
from foms.areas.settlement.service.channel.columns import (
    BASES,
    BASIS_LABELS,
    DAILY_SUMS,
    DEFAULT_BASIS,
    DEFAULT_GRANULARITY,
    DEFAULT_LEDGER,
    DEFAULT_PER_PAGE,
    GRANULARITIES,
    LEDGER_KINDS,
    MAX_PER_PAGE,
    VAT_AMOUNTS,
    ZERO,
    day_text,
    mask_account_no,
    money,
    to_decimal,
)
from foms.areas.settlement.service.channel.ledger import build_ledger
from foms.areas.settlement.service.channel.recon import (
    EXCEPTION_CAP,
    build_exceptions,
    build_reconcile,
)
from foms.areas.settlement.service.channel.strip import (
    build_kpi,
    build_sync,
    check_range,
    fold_cases,
    held_back,
    previous_month_end,
    sum_daily,
)
from foms.core.clock import get_today_kst
from foms.services.integrations.naver_commerce.settle_enums import (
    BANK_TYPES,
    COMMISSION_TYPES,
    SETTLE_METHOD_TYPES,
    label,
)
from models import NaverSettleDaily

__all__ = ["build_channel_dashboard", "previous_range"]

_ONE_DAY = datetime.timedelta(days=1)

#: 결제 정산액에서 정산 금액까지 이어지는 막대. 뺄 금액은 네이버가 음수로 보내므로 그대로 그린다.
_WATERFALL = (
    ("pay_settle", "결제 정산액"),
    ("commission", "수수료"),
    ("benefit", "혜택 정산"),
    ("deduction_restore", "공제 환급"),
    ("holdback", "지급 보류·한도"),
    ("minus_charge", "충전금 상계"),
    ("settle_amount", "정산 금액"),
)


def _check_choices(basis: str, granularity: str, ledger: str) -> None:
    """고를 수 없는 값이면 화면에 보일 까닭을 담아 ValueError 를 낸다."""
    for name, picked, allowed in (
        ("basis", basis, BASES),
        ("granularity", granularity, GRANULARITIES),
        ("ledger", ledger, LEDGER_KINDS),
    ):
        if picked not in allowed:
            raise ValueError(f"{name} 는 {'|'.join(allowed)} 중 하나여야 합니다: {picked!r}")


def previous_range(
    date_from: datetime.date, date_to: datetime.date, granularity: str = DEFAULT_GRANULARITY
) -> tuple[datetime.date, datetime.date]:
    """견줘 볼 바로 앞 기간의 (첫날, 끝날)을 구한다.

    월별로 볼 때 1일부터 말일까지 꽉 찬 달이면 같은 달 수만큼 앞으로 간다. 일수로 맞추면
    2월의 앞 기간이 1월 4일부터가 되어 '전월 대비'가 틀린다. 나머지는 같은 일수만큼 앞이다.
    """
    last_day = date_from - _ONE_DAY
    if granularity == "month" and date_from.day == 1 and (date_to + _ONE_DAY).day == 1:
        months = (date_to.year - date_from.year) * 12 + date_to.month - date_from.month + 1
        year, month = divmod(date_from.year * 12 + date_from.month - 1 - months, 12)
        return datetime.date(year, month + 1, 1), last_day
    return date_from - (date_to - date_from) - _ONE_DAY, last_day


def _bucket_key(day: datetime.date, granularity: str) -> str:
    """날짜가 들어갈 막대의 첫날. 주는 월요일, 달은 1일로 적는다."""
    if granularity == "month":
        day = day.replace(day=1)
    elif granularity == "week":
        day -= datetime.timedelta(days=day.weekday())
    return day.isoformat()


def _bucket_item(key: str, rows: Sequence[NaverSettleDaily]) -> dict[str, Any]:
    """막대 하나의 금액. `completed` 는 그 안의 정산이 모두 끝났을 때만 참이다."""
    done = [row for row in rows if row.settle_complete_date is not None]
    waiting = [row for row in rows if row.settle_complete_date is None]
    sums = {
        name: sum((to_decimal(getattr(row, column)) for row in rows), ZERO)
        for name, column in DAILY_SUMS
    }
    sums["holdback"] = sum((held_back(row) for row in rows), ZERO)
    sums["settled_amount"] = sum((to_decimal(row.settle_amount) for row in done), ZERO)
    sums["expected_amount"] = sum((to_decimal(row.settle_amount) for row in waiting), ZERO)
    amounts = {name: money(amount) for name, amount in sums.items()}
    return {"date": key, "completed": bool(done) and not waiting, **amounts}


def _build_daily(
    rows: Sequence[NaverSettleDaily], span: Span, granularity: str
) -> list[dict[str, Any]]:
    """정산 흐름 막대를 만든다. 정산이 없는 날도 0 으로 채우되, 기간이 통째로 비면 빈 목록이다."""
    if not rows:
        return []
    length = (span.date_to - span.date_from).days + 1
    days = (span.date_from + _ONE_DAY * offset for offset in range(length))
    buckets: dict[str, list[NaverSettleDaily]] = {
        _bucket_key(day, granularity): [] for day in days
    }
    for row in rows:
        buckets[_bucket_key(row.settle_expect_date, granularity)].append(row)
    return [_bucket_item(key, found) for key, found in buckets.items()]


def _build_deposits(rows: Sequence[NaverSettleDaily]) -> list[dict[str, Any]]:
    """돈이 들어온 길(계좌 이체, 충전금 상계)마다 금액과 건수를 모아 금액이 큰 차례로 준다.

    정산액이 0 인 날은 들어온 돈이 없고 은행 칸도 비어 있어서 뺀다.
    """
    found: dict[tuple[str, str, str, str], list[Decimal]] = {}
    for row in rows:
        amount = to_decimal(row.settle_amount)
        if amount:
            names = (row.settle_method_type, row.bank_type, row.depositor_name)
            method, bank, depositor = (str(name or "") for name in names)
            key = (method, bank, depositor, mask_account_no(row.account_no))
            found.setdefault(key, []).append(amount)
    deposits = [
        {
            "method": method or None,
            # 정산 예정일이 오기 전에는 네이버가 입금 방법을 비워 보낸다.
            "method_label": label(SETTLE_METHOD_TYPES, method) or "미정(정산 예정)",
            "bank_type": bank or None,
            "bank_label": label(BANK_TYPES, bank),
            "depositor_name": depositor or None,
            "account_no_masked": account,
            "amount": money(sum(amounts, ZERO)),
            "count": len(amounts),
        }
        for (method, bank, depositor, account), amounts in found.items()
    ]
    return sorted(deposits, key=lambda item: abs(item["amount"]), reverse=True)


def _hold_amounts(hold: Decimal, limit: Decimal) -> dict[str, Any]:
    """지급 보류와 한도 보류, 둘을 더한 값."""
    return {
        "pay_holdback": money(hold),
        "settlement_limit": money(limit),
        "amount": money(hold + limit),
    }


def _hold_sides(
    held: tuple[Decimal, Decimal], released: tuple[Decimal, Decimal]
) -> dict[str, dict[str, Any]]:
    """잡힌 금액(음수), 풀린 금액(양수), 둘을 더한 금액을 나란히 적는다."""
    return {
        "held": _hold_amounts(*held),
        "released": _hold_amounts(*released),
        "net": _hold_amounts(held[0] + released[0], held[1] + released[1]),
    }


def _hold_item(row: NaverSettleDaily) -> dict[str, Any]:
    """보류가 있었던 하루."""
    method = str(row.settle_method_type or "").upper()
    return {
        "date": day_text(row.settle_expect_date),
        "settle_method_type": row.settle_method_type,
        "settle_method_label": label(SETTLE_METHOD_TYPES, method) or "미정",
        **_hold_amounts(
            to_decimal(row.pay_holdback_amount), to_decimal(row.settlement_limit_amount)
        ),
        "completed": row.settle_complete_date is not None,
    }


def _build_holdback(
    db: Session | scoped_session, channel: str, rows: Sequence[NaverSettleDaily]
) -> dict[str, Any]:
    """보류가 있었던 날의 목록, 기간 안의 합계, 지금까지 쌓인 잔액을 만든다.

    잡힌 날과 풀린 날이 서로 다른 기간에 들 수 있어, 잔액은 받아 둔 모든 날에서 더한다.
    """
    holds = [to_decimal(row.pay_holdback_amount) for row in rows]
    limits = [to_decimal(row.settlement_limit_amount) for row in rows]
    touched = [row for row, hold, limit in zip(rows, holds, limits, strict=True) if hold or limit]
    held_hold, freed_hold, held_limit, freed_limit, since, until = read_holdback_sums(db, channel)
    balance = _hold_sides(
        (to_decimal(held_hold), to_decimal(held_limit)),
        (to_decimal(freed_hold), to_decimal(freed_limit)),
    )
    window = _hold_sides(
        (sum((min(hold, ZERO) for hold in holds), ZERO), sum((min(x, ZERO) for x in limits), ZERO)),
        (sum((max(hold, ZERO) for hold in holds), ZERO), sum((max(x, ZERO) for x in limits), ZERO)),
    )
    return {
        "rows": [_hold_item(row) for row in reversed(touched)],
        "count": len(touched),
        "total": _hold_amounts(sum(holds, ZERO), sum(limits, ZERO)),
        "window": window,
        "balance": {**balance, "since": day_text(since), "until": day_text(until)},
    }


def _build_commission(db: Session | scoped_session, span: Span) -> dict[str, Any]:
    """수수료를 종류별로 나누고, 매출 연동 수수료가 상한을 얼마나 썼는지 적는다.

    합계는 수수료 상세에서 더한 값이라 일별 정산의 수수료와 다를 수 있다. 다르면 자료가
    덜 들어온 것이므로 한쪽에 맞추지 않는다.
    """
    kinds = [(str(code or ""), to_decimal(amount)) for code, amount in read_commission_types(db, span)]
    kinds.sort(key=lambda kind: abs(kind[1]), reverse=True)
    whole = sum((abs(amount) for _code, amount in kinds), ZERO)
    return {
        "by_type": [
            {
                "type": code or None,
                "label": label(COMMISSION_TYPES, code),
                "amount": money(amount),
                "share": float(abs(amount) / whole) if whole else None,
            }
            for code, amount in kinds
        ],
        "total": money(sum((amount for _code, amount in kinds), ZERO)),
        "max_interlock": {
            "amount": money(read_interlock_charged(db, span), default=0),
            "cap": money(read_interlock_cap(db, span), default=0),
        },
    }


def _build_vat(db: Session | scoped_session, span: Span, today: datetime.date) -> dict[str, Any]:
    """부가세를 매출이 일어난 날로 묶는다. 아직 받을 수 없는 이번 달은 0 으로 그리지 않고 뺀다."""
    available_to = previous_month_end(today)
    last_day = min(span.date_to, available_to)
    has_days = span.date_from <= last_day
    rows = read_vat_days(db, span._replace(date_to=last_day)) if has_days else []
    totals = dict.fromkeys((name for name, _column in VAT_AMOUNTS), ZERO)
    days: dict[datetime.date, dict[str, Decimal]] = {}
    for row in rows:
        day = days.setdefault(row.settle_basis_date, dict.fromkeys(totals, ZERO))
        for name, column in VAT_AMOUNTS:
            amount = to_decimal(getattr(row, column))
            day[name] += amount
            totals[name] += amount
    return {
        "available_to": available_to.isoformat(),
        "rows": [
            {"date": day.isoformat(), **{name: money(amount) for name, amount in sums.items()}}
            for day, sums in days.items()
        ],
        "total": {name: money(amount) for name, amount in totals.items()},
        "final": bool(rows) and all(row.is_final for row in rows),
    }


def _build_blocks(
    db: Session | scoped_session, span: Span, prev: Span, granularity: str, today: datetime.date
) -> dict[str, Any]:
    """장부 표를 뺀 나머지 묶음을 만든다. 일별 행과 건별 묶음은 한 번만 읽어 나눠 쓴다."""
    rows, prev_rows = read_daily_rows(db, span), read_daily_rows(db, prev)
    cases, prev_cases = (fold_cases(read_case_groups(db, term, today)) for term in (span, prev))
    totals = sum_daily(rows)
    reconcile = build_reconcile(totals, cases)
    exceptions, counts = build_exceptions(db, span, rows, cases, reconcile, today)
    return {
        "sync": build_sync(db, today),
        "kpi": {**build_kpi(totals, cases), "prev": build_kpi(sum_daily(prev_rows), prev_cases)},
        "daily": _build_daily(rows, span, granularity),
        "daily_prev": _build_daily(prev_rows, prev, granularity),
        "waterfall": [
            {"key": key, "label": text, "amount": money(totals[key])} for key, text in _WATERFALL
        ],
        "deposit_channels": _build_deposits(rows),
        "reconcile": reconcile,
        "holdback": _build_holdback(db, span.channel, rows),
        "commission": _build_commission(db, span),
        "vat": _build_vat(db, span, today),
        "exceptions": exceptions,
        "exception_totals": counts,
        "exception_cap": EXCEPTION_CAP,
    }


def build_channel_dashboard(
    db: Session | scoped_session,
    *,
    date_from: datetime.date,
    date_to: datetime.date,
    channel: str = NAVER_CHANNEL,
    basis: str = DEFAULT_BASIS,
    page: int = 1,
    granularity: str = DEFAULT_GRANULARITY,
    ledger: str = DEFAULT_LEDGER,
    per_page: int = DEFAULT_PER_PAGE,
    filters: dict[str, Any] | None = None,
    today: datetime.date | None = None,
) -> dict[str, Any]:
    """네이버 정산 탭이 한 번에 그릴 것을 모두 모은다. 자료를 고치지는 않는다.

    `basis`, `page`, `per_page`, `filters` 는 장부 표에만 쓴다. 위쪽 숫자는 늘 정산 예정일로 센다.

    Raises:
        ValueError: 고를 수 없는 값이거나, 기간이 거꾸로이거나 너무 길 때.
    """
    _check_choices(basis, granularity, ledger)
    check_range(date_from, date_to)
    today = today or get_today_kst()
    per_page = max(1, min(int(per_page or DEFAULT_PER_PAGE), MAX_PER_PAGE))
    span = Span(channel, date_from, date_to)
    prev = Span(channel, *previous_range(date_from, date_to, granularity))
    prev_days = {"from": prev.date_from.isoformat(), "to": prev.date_to.isoformat()}
    return {
        "channel": channel,
        "basis": basis,
        "basis_label": BASIS_LABELS[basis],
        "range": {"from": date_from.isoformat(), "to": date_to.isoformat(), "prev": prev_days},
        "granularity": granularity,
        **_build_blocks(db, span, prev, granularity, today),
        "ledger": build_ledger(
            db,
            span,
            kind=ledger,
            basis=basis,
            page=page,
            per_page=per_page,
            filters=filters or {},
        ),
    }
