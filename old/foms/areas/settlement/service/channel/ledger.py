"""정산 장부 표를 만든다. 날짜별 합계는 기간 전체, 행은 보고 있는 한 쪽이다."""

from __future__ import annotations

import math
from collections.abc import Sequence
from typing import Any

from sqlalchemy import Row
from sqlalchemy.orm import Session, scoped_session

from foms.areas.settlement.queries.channel import Span
from foms.areas.settlement.queries.channel_ledger import (
    LedgerSpec,
    LedgerView,
    read_ledger_days,
    read_ledger_gaps,
    read_ledger_page,
)
from foms.areas.settlement.service.channel.columns import (
    BASIS_LABELS,
    DATE,
    DEFAULT_BASIS,
    ENUM_MAPS,
    LEDGER_AMOUNT_LABELS,
    LEDGER_BASES,
    LEDGER_SPEC,
    MONEY,
    ZERO,
    day_text,
    money,
    to_decimal,
)
from foms.services.integrations.naver_commerce.settle_enums import label
from models import NaverSettleCase

__all__ = ["build_ledger"]


_WRITERS = {DATE: day_text, MONEY: money}


def _row_item(row: Any, spec: LedgerSpec) -> dict[str, Any]:
    """장부 한 행을 응답 모양으로 바꾼다. 코드 값 칸 뒤에는 한글 이름 칸을 붙인다."""
    item: dict[str, Any] = {}
    for name, kind in spec.fields:
        value = getattr(row, name)
        write = _WRITERS.get(kind)
        item[name] = write(value) if write else value
        if name in ENUM_MAPS:
            item[f"{name}_label"] = label(ENUM_MAPS[name], value)
    # 우리 주문과 잇는 칸은 건별 정산에만 있다.
    is_case = isinstance(row, NaverSettleCase)
    item.update(
        match_status=row.match_status if is_case else "NA",
        foms_order_id=row.foms_order_id if is_case else None,
        raw=row.raw_snapshot,
    )
    return item


def _sum_days(days: Sequence[Row[Any]], kind: str) -> dict[str, Any]:
    """장부에 걸린 모든 행의 건수와 금액. 날짜별 합계를 더하므로 DB 를 더 읽지 않는다."""
    return {
        "count": sum(count for _day, count, _amount in days),
        "amount": money(sum((to_decimal(amount) for _day, _count, amount in days), ZERO)),
        "amount_column": LEDGER_SPEC[kind].amount_column,
        "amount_label": LEDGER_AMOUNT_LABELS[kind],
    }


def build_ledger(
    db: Session | scoped_session,
    span: Span,
    *,
    kind: str,
    basis: str,
    page: int,
    per_page: int,
    filters: dict[str, Any],
) -> dict[str, Any]:
    """장부 한 쪽과 기간 전체의 날짜별 합계를 만든다.

    Args:
        db: DB 세션.
        span: 채널과 기간.
        kind: 장부 종류. `LEDGER_KINDS` 가운데 하나.
        basis: 고른 기준일. 장부에 그 날짜가 없으면 그 장부의 첫 기준일로 본다.
        page: 1 부터 세는 쪽 번호. 끝을 넘으면 마지막 쪽을 준다.
        per_page: 한 쪽에 실을 행 수.
        filters: `type`(코드 값)과 `q`(검색 글자).
    """
    spec, bases = LEDGER_SPEC[kind], LEDGER_BASES[kind]
    used = basis if basis in bases else bases[0]
    view = LedgerView(spec, used, span, filters)
    # 부가세 장부에는 정산 예정일이 없어 빠진 행을 셀 수 없다.
    countable = used != DEFAULT_BASIS and DEFAULT_BASIS in bases
    excluded, shifted_out = read_ledger_gaps(db, view) if countable else (0, 0)
    days = read_ledger_days(db, view)
    totals = _sum_days(days, kind)
    total = totals["count"]
    pages = max(1, math.ceil(total / per_page))
    page = max(1, min(int(page or 1), pages))
    rows = read_ledger_page(db, view, limit=per_page, offset=(page - 1) * per_page)
    return {
        "kind": kind,
        "groups": [
            {"date": day_text(day), "count": count, "amount": money(amount, default=0)}
            for day, count, amount in days
        ],
        "rows": [_row_item(row, spec) for row in rows],
        "pagination": {"page": page, "per_page": per_page, "total": total, "pages": pages},
        "totals": totals,
        "axis": {
            "basis": used,
            "label": BASIS_LABELS[used],
            "supported": basis in bases,
            "excluded": excluded,
            "shifted_out": shifted_out,
        },
    }
