"""네이버 정산 장부 세 가지(건별, 수수료, 부가세 건별)를 한 가지 방법으로 읽는다."""

from __future__ import annotations

import datetime
from collections.abc import Mapping, Sequence
from typing import Any, NamedTuple

from sqlalchemy import ColumnElement, Row, and_, case, func, or_, select
from sqlalchemy.orm import Session, scoped_session

from foms.areas.settlement.queries.channel import Span
from models import NaverSettleCase, NaverSettleCommission, NaverVatCase

__all__ = [
    "BASIS_COLUMNS",
    "LedgerSpec",
    "LedgerView",
    "read_ledger_days",
    "read_ledger_gaps",
    "read_ledger_page",
]

#: 기준일 이름 → 날짜 칸. 정산 예정일만 비어 있으면 조회일을 대신 쓴다.
BASIS_COLUMNS = {
    "expect": "settle_expect_date",
    "complete": "settle_complete_date",
    "basis": "settle_basis_date",
    "pay": "pay_date",
}

LedgerModel = type[NaverSettleCase] | type[NaverSettleCommission] | type[NaverVatCase]


class LedgerSpec(NamedTuple):
    """장부 한 가지가 어느 표의 어느 칸을 쓰는지."""

    model: LedgerModel
    fields: tuple[tuple[str, str], ...]
    amount_column: str
    type_fields: tuple[str, ...]
    search_fields: tuple[str, ...]


class LedgerView(NamedTuple):
    """장부를 어떤 기준일과 기간, 어떤 조건으로 볼지."""

    spec: LedgerSpec
    basis: str
    span: Span
    filters: Mapping[str, Any]


def _expect_day(model: Any) -> ColumnElement[Any]:
    """정산 예정일. 아직 없으면 조회일을 쓴다."""
    return func.coalesce(model.settle_expect_date, model.search_date)


def _basis_day(model: Any, basis: str) -> Any:
    """기준일의 날짜 칸. 예정일이 아니면 비어 있어도 다른 날짜로 채우지 않는다."""
    return _expect_day(model) if basis == "expect" else getattr(model, BASIS_COLUMNS[basis])


def _ledger_filters(
    model: Any, spec: LedgerSpec, filters: Mapping[str, Any]
) -> list[ColumnElement[bool]]:
    """화면에서 고른 유형과 검색어를 조건으로 바꾼다."""
    clauses = []
    wanted = str(filters.get("type") or "").strip()
    if wanted:
        clauses.append(or_(*[getattr(model, name) == wanted for name in spec.type_fields]))
    query = str(filters.get("q") or "").strip()
    if query:
        clauses.append(
            or_(*[getattr(model, name).ilike(f"%{query}%") for name in spec.search_fields])
        )
    return clauses


def _axis_gap_counts(
    db: Session | scoped_session,
    model: Any,
    axis: Any,
    scope_filters: Sequence[ColumnElement[bool]],
    channel: str,
    date_from: datetime.date,
    date_to: datetime.date,
) -> tuple[int, int]:
    """예정일로는 기간에 들지만 고른 기준일 때문에 빠진 행을 센다.

    Returns:
        (기준일이 비어서 빠진 행 수, 기준일이 기간 밖이라 빠진 행 수). 두 수는 겹치지 않는다.
    """
    expect = _expect_day(model)
    moved_out = and_(axis.isnot(None), or_(axis < date_from, axis > date_to))
    counts = select(
        func.count(case((axis.is_(None), model.id))), func.count(case((moved_out, model.id)))
    )
    in_window = (model.channel == channel, expect >= date_from, expect <= date_to)
    empty, moved = db.execute(counts.where(*in_window, *scope_filters)).one()
    return int(empty or 0), int(moved or 0)


def read_ledger_gaps(db: Session | scoped_session, view: LedgerView) -> tuple[int, int]:
    """고른 기준일 때문에 장부에서 빠진 (날짜가 빈 행 수, 다른 기간으로 간 행 수)를 센다."""
    model = view.spec.model
    clauses = _ledger_filters(model, view.spec, view.filters)
    return _axis_gap_counts(db, model, _basis_day(model, view.basis), clauses, *view.span)


def _view_scope(view: LedgerView) -> list[ColumnElement[bool]]:
    """장부에 보일 행을 고르는 조건."""
    model, span = view.spec.model, view.span
    day = _basis_day(model, view.basis)
    in_span = [model.channel == span.channel, day >= span.date_from, day <= span.date_to]
    return in_span + _ledger_filters(model, view.spec, view.filters)


def read_ledger_days(db: Session | scoped_session, view: LedgerView) -> Sequence[Row[Any]]:
    """기간 전체를 날짜로 묶어 (날짜, 건수, 금액 합)을 늦은 날짜부터 읽는다."""
    model = view.spec.model
    day = _basis_day(model, view.basis)
    amount = getattr(model, view.spec.amount_column)
    days = select(day, func.count(model.id), func.sum(amount)).where(*_view_scope(view))
    return db.execute(days.group_by(day).order_by(day.desc())).all()


def read_ledger_page(
    db: Session | scoped_session, view: LedgerView, *, limit: int, offset: int
) -> Sequence[Any]:
    """장부 한 쪽에 실을 행을 늦은 날짜부터 읽는다."""
    model = view.spec.model
    newest_first = (_basis_day(model, view.basis).desc(), model.id.desc())
    rows = select(model).where(*_view_scope(view)).order_by(*newest_first)
    return db.scalars(rows.limit(limit).offset(offset)).all()
