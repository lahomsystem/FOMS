"""네이버 정산의 숫자를 서로 맞춰 보고, 사람이 살펴볼 것을 목록으로 만든다."""

from __future__ import annotations

import datetime
from collections.abc import Iterable, Mapping, Sequence
from decimal import Decimal
from itertools import chain
from typing import Any, NamedTuple

from sqlalchemy import Row
from sqlalchemy.orm import Session, scoped_session

from foms.areas.settlement.queries.channel import (
    Span,
    last_started_run,
    read_matched_orders,
    read_order_docs,
    read_unmatched_rows,
)
from foms.areas.settlement.service.channel.columns import day_text, money, to_decimal
from foms.core.order_doc import read_doc, shipping_price
from models import NaverSettleCase, NaverSettleDaily, NaverSettleSyncRun

__all__ = [
    "EXCEPTION_CAP",
    "build_exceptions",
    "build_reconcile",
    "count_exceptions",
    "find_basics",
]

#: 살펴볼 것 목록에 갈래마다 싣는 최대 행 수. 건수는 자르기 전 것으로 센다.
EXCEPTION_CAP = 50

#: 살펴볼 것의 종류. 한 건도 없는 종류도 0 으로 답한다.
_KINDS = (
    "UNMATCHED",
    "UNLINKED",
    "HOLDBACK",
    "LIMIT",
    "NEGATIVE",
    "RETRO",
    "COUNT_MISMATCH",
    "SYNC_FAILED",
    "AMOUNT_DIFF",
)

_WORKBENCH_URL = "/admin/naver-ingest/triage"
_INGEST_URL = "/admin/naver-ingest"

Item = dict[str, Any]


class Basics(NamedTuple):
    """요약 띠와 탭이 함께 세는 살펴볼 것. 상한으로 자르기 전이다."""

    daily: list[Item]
    changed: list[Item]
    mismatch: list[Item]
    failed: list[Item]


def build_reconcile(totals: Mapping[str, Decimal], case_stats: Mapping[str, Any]) -> Item:
    """일별 정산과 건별 정산의 결제 정산액을 견준다. 자료를 다 받았으면 차이는 0 이다."""
    daily, cases = totals["pay_settle"], case_stats["pay_settle"]
    return {
        "daily_total": money(daily),
        "case_total": money(cases),
        "diff": money(daily - cases),
    }


def _days_since(day: str | None, today: datetime.date) -> int | None:
    """그날부터 오늘까지 며칠 지났는지. 날짜를 모르거나 읽을 수 없으면 None 이다."""
    if not day:
        return None
    try:
        return (today - datetime.date.fromisoformat(day)).days
    except ValueError:
        return None


def _item(kind: str, text: str, day: Any, amount: Any, today: datetime.date, ref: Item) -> Item:
    """살펴볼 것 한 줄. 눌러서 갈 곳이 있으면 부른 쪽이 `action_url` 을 채운다."""
    date = day_text(day)
    return {
        "kind": kind,
        "label": text,
        "date": date,
        "amount": money(amount),
        "age_days": _days_since(date, today),
        "ref": ref,
        "action_url": None,
    }


def _daily_items(rows: Sequence[NaverSettleDaily], today: datetime.date) -> list[Item]:
    """일별 정산에서 지급 보류, 한도 보류, 음수 정산을 찾는다."""
    found = []
    for row in rows:
        day = row.settle_expect_date
        ref = {"settle_expect_date": day_text(day), "settle_method_type": row.settle_method_type}
        hold, limit = row.pay_holdback_amount, row.settlement_limit_amount
        if to_decimal(hold) != 0:
            found.append(_item("HOLDBACK", "지급 보류", day, hold, today, ref))
        if to_decimal(limit) != 0:
            found.append(_item("LIMIT", "정산 한도 보류/해제", day, limit, today, ref))
        if to_decimal(row.settle_amount) < 0:
            text = "음수 정산(취소·환급)"
            found.append(_item("NEGATIVE", text, day, row.settle_amount, today, ref))
    return found


def _unmatched_item(row: NaverSettleCase, today: datetime.date) -> Item:
    """우리 주문과 이어지지 않은 정산 한 줄. 이어 붙일 수 있는 화면의 주소를 함께 준다."""
    link_id = row.link_id
    if link_id is None:
        kind, text, url = "UNLINKED", "수집 전 주문(링크 없음)", _INGEST_URL
    else:
        kind, text = "UNMATCHED", "워크벤치 대기(주문 미생성)"
        url = f"{_WORKBENCH_URL}?link_id={link_id}"
    ref = {
        "order_id": row.order_id,
        "product_order_id": row.product_order_id,
        "product_name": row.product_name,
        "link_id": link_id,
    }
    day = row.settle_expect_date or row.search_date
    return {**_item(kind, text, day, row.settle_expect_amount, today, ref), "action_url": url}


def _unmatched_items(db: Session | scoped_session, span: Span, today: datetime.date) -> list[Item]:
    """이어지지 않은 정산을 수집된 것, 수집 안 된 것 차례로 싣는다.

    한쪽이 많아도 다른 쪽이 목록에서 밀려나지 않도록 상한을 따로 둔다.
    """
    linked = read_unmatched_rows(db, span, linked=True, limit=EXCEPTION_CAP)
    unlinked = read_unmatched_rows(db, span, linked=False, limit=EXCEPTION_CAP)
    return [_unmatched_item(row, today) for row in (*linked, *unlinked)]


def _changed_items(run: NaverSettleSyncRun | None, today: datetime.date) -> list[Item]:
    """마지막 동기화에서 이미 확정된 날의 금액이 바뀐 것을 찾는다."""
    changes = ((run.stats if run else None) or {}).get("retro_changes") or []
    found = []
    for change in changes:
        if not isinstance(change, dict):
            continue
        moved = to_decimal(change.get("new_total")) - to_decimal(change.get("old_total"))
        text = "소급 변경(확정 후 값 변동)"
        found.append(_item("RETRO", text, change.get("date"), moved, today, dict(change)))
    return found


def _mismatch_items(reconcile: Item, today: datetime.date) -> list[Item]:
    """일별과 건별 합계가 다르면 한 줄을 만든다."""
    diff = reconcile["diff"]
    if not diff:
        return []
    ref = {"daily_total": reconcile["daily_total"], "case_total": reconcile["case_total"]}
    return [_item("COUNT_MISMATCH", "일별↔건별 합계 불일치", None, diff, today, ref)]


def _failed_run_items(run: NaverSettleSyncRun | None, today: datetime.date) -> list[Item]:
    """마지막 동기화가 실패했으면 한 줄을 만든다. 화면의 숫자가 모두 옛것이라는 뜻이다."""
    if run is None or run.status != "FAILED":
        return []
    reason = " ".join(str(run.error or "").split())[:80] or "사유 미상"
    ref = {
        "run_id": run.id,
        "status": "FAILED",
        "trigger": run.trigger,
        "started_at": run.started_at.isoformat(),
        "error": run.error,
    }
    return [_item("SYNC_FAILED", f"동기화 실패: {reason}", run.started_at, None, today, ref)]


def _amount_diff_item(row: Row[Any], price: int | None, today: datetime.date) -> Item | None:
    """주문 하나의 결제 정산액과 출고가를 견준다. 같으면 None 이다.

    둘 가운데 하나라도 없으면 다른 것으로 본다. 차액은 만들지 않고 두 값을 나란히 보여 준다.
    """
    order_id, paid, count, cancelled, last_day = row
    if price is not None and paid is not None and to_decimal(price) == to_decimal(paid):
        return None
    ref = {
        "order_id": order_id,
        "pay_settle_total": money(paid),
        "shipping_price": price,
        "case_count": count,
        "has_cancel_row": bool(cancelled),
    }
    item = _item("AMOUNT_DIFF", "정산액≠출고가", last_day, paid, today, ref)
    return {**item, "action_url": f"/erp/orders/{order_id}"}


def _amount_diff_items(
    db: Session | scoped_session, span: Span, today: datetime.date
) -> list[Item]:
    """결제 정산액이 출고가와 다른 주문을 늦은 날짜부터 찾는다."""
    orders = read_matched_orders(db, span)
    docs = read_order_docs(db, [row[0] for row in orders])
    prices = {order_id: shipping_price(read_doc(doc)) for order_id, doc in docs}
    items = [_amount_diff_item(row, prices.get(row[0]), today) for row in orders]
    found = [item for item in items if item]
    return sorted(
        found, key=lambda item: (item["date"] or "", item["ref"]["order_id"]), reverse=True
    )


def find_basics(
    db: Session | scoped_session,
    channel: str,
    rows: Sequence[NaverSettleDaily],
    reconcile: Item,
    today: datetime.date,
) -> Basics:
    """요약 띠와 탭이 함께 세는 것을 찾는다. DB 는 마지막 동기화 실행을 한 번만 읽는다."""
    run = last_started_run(db, channel)
    return Basics(
        daily=_daily_items(rows, today),
        changed=_changed_items(run, today),
        mismatch=_mismatch_items(reconcile, today),
        failed=_failed_run_items(run, today),
    )


def count_exceptions(case_stats: Mapping[str, Any], found: Iterable[Item]) -> dict[str, int]:
    """종류마다 몇 건인지와 모두 몇 건인지를 센다.

    Args:
        case_stats: 건별 정산 통계. 이어지지 않은 정산은 목록이 상한에서 잘리므로 여기서 센다.
        found: 상한으로 자르기 전의 나머지 목록.
    """
    counts = dict.fromkeys(_KINDS, 0)
    counts["UNMATCHED"] = case_stats["unmatched_pending"]
    counts["UNLINKED"] = case_stats["unmatched_unlinked"]
    for item in found:
        counts[item["kind"]] += 1
    return {**counts, "total": sum(counts.values())}


def build_exceptions(
    db: Session | scoped_session,
    span: Span,
    rows: Sequence[NaverSettleDaily],
    case_stats: Mapping[str, Any],
    reconcile: Item,
    today: datetime.date,
) -> tuple[list[Item], dict[str, int]]:
    """탭에 보일 살펴볼 것 목록과 종류별 건수를 만든다.

    먼저 손대야 할 것이 앞에 온다. 동기화 실패가 맨 앞인 까닭은 다른 숫자가 모두 옛것이기
    때문이고, 출고가와 다른 주문이 맨 뒤인 까닭은 품목을 아직 안 넣은 주문일 때가 많아서다.
    """
    unmatched = _unmatched_items(db, span, today)
    basics = find_basics(db, span.channel, rows, reconcile, today)
    amounts = _amount_diff_items(db, span, today)
    listed = [
        *basics.failed,
        *unmatched,
        *basics.daily[:EXCEPTION_CAP],
        *basics.changed[:EXCEPTION_CAP],
        *basics.mismatch,
        *amounts[:EXCEPTION_CAP],
    ]
    return listed, count_exceptions(case_stats, chain(*basics, amounts))
