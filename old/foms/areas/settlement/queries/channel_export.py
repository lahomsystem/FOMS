"""내려받을 네이버 정산 자료를 표에서 조금씩 읽는다."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any, NamedTuple

from sqlalchemy import ColumnElement, func, or_, select
from sqlalchemy.orm import Session, scoped_session

from foms.areas.settlement.queries.channel import Span
from foms.areas.settlement.queries.channel_ledger import BASIS_COLUMNS
from models import (
    NaverSettleCase,
    NaverSettleCommission,
    NaverSettleDaily,
    NaverVatCase,
    NaverVatDaily,
)

__all__ = [
    "BASIS_AWARE",
    "FILTER_FIELDS",
    "ExportScope",
    "effective_basis",
    "read_export_rows",
]

#: 한 번에 읽어 오는 행 수.
_CHUNK = 500

_MODELS: dict[str, Any] = {
    "settle_daily": NaverSettleDaily,
    "settle_case": NaverSettleCase,
    "commission": NaverSettleCommission,
    "vat_daily": NaverVatDaily,
    "vat_case": NaverVatCase,
    "settle_case_sheet": NaverSettleCase,
}

#: 기준일을 고르지 않았을 때 볼 날짜 칸. 앞의 칸이 비어 있으면 뒤의 칸을 쓴다.
_AXIS_FALLBACK = {
    "settle_daily": ("settle_expect_date",),
    "settle_case": ("settle_expect_date", "search_date"),
    "commission": ("settle_expect_date", "search_date"),
    "vat_daily": ("settle_basis_date",),
    "vat_case": ("settle_basis_date",),
    "settle_case_sheet": ("settle_expect_date", "search_date"),
}

#: 기준일을 고를 수 있는 종류. 나머지는 볼 날짜가 하나뿐이다.
BASIS_AWARE = frozenset({"settle_case", "commission", "settle_case_sheet"})

_CASE_FILTERS = (
    ("product_order_type", "settle_type"),
    ("order_id", "product_order_id", "purchaser_name"),
)

#: 종류 → (유형을 찾는 칸, 검색어를 찾는 칸). 비어 있으면 그 조건을 받지 않는다.
FILTER_FIELDS: dict[str, tuple[tuple[str, ...], tuple[str, ...]]] = {
    "settle_daily": ((), ()),
    "settle_case": _CASE_FILTERS,
    "commission": (("commission_type", "pay_means_type"), ("order_no", "product_order_id")),
    "vat_daily": ((), ()),
    "vat_case": (("detail_type", "status"), ("order_id", "product_order_id")),
    "settle_case_sheet": _CASE_FILTERS,
}


class ExportScope(NamedTuple):
    """어떤 종류를 어떤 기준일과 기간, 어떤 조건으로 내려받을지. 빈 글자는 조건이 없다는 뜻이다."""

    kind: str
    basis: str
    span: Span
    type_code: str
    search: str


def effective_basis(kind: str, basis: str) -> str:
    """파일에 실제로 쓰이는 기준일. 고른 기준일의 날짜 칸이 표에 없으면 예정일로 본다."""
    if kind not in BASIS_AWARE:
        return "basis" if _AXIS_FALLBACK[kind][0] == "settle_basis_date" else "expect"
    has_day = basis in BASIS_COLUMNS and hasattr(_MODELS[kind], BASIS_COLUMNS[basis])
    return basis if has_day else "expect"


def _axis_expr(kind: str, basis: str) -> Any:
    """기간을 재는 날짜 칸. 예정일만 비었을 때 조회일로 대신한다."""
    model, name = _MODELS[kind], effective_basis(kind, basis)
    if name != "expect":
        return getattr(model, BASIS_COLUMNS[name])
    days = [getattr(model, column) for column in _AXIS_FALLBACK[kind]]
    return days[0] if len(days) == 1 else func.coalesce(*days)


def _picked(scope: ExportScope) -> Iterator[ColumnElement[bool]]:
    """고른 유형과 검색어를 조건으로 바꾼다. 여러 칸 가운데 하나만 맞아도 싣는다."""
    model = _MODELS[scope.kind]
    type_fields, search_fields = FILTER_FIELDS[scope.kind]
    if scope.type_code:
        yield or_(*[getattr(model, field) == scope.type_code for field in type_fields])
    if scope.search:
        pattern = f"%{scope.search}%"
        yield or_(*[getattr(model, field).ilike(pattern) for field in search_fields])


def read_export_rows(db: Session | scoped_session, scope: ExportScope) -> Iterator[Any]:
    """이른 날짜부터 한 행씩 준다. 첫 행을 달라고 할 때까지 표를 읽지 않는다."""
    model, span = _MODELS[scope.kind], scope.span
    day = _axis_expr(scope.kind, scope.basis)
    rows = select(model).where(
        model.channel == span.channel, day >= span.date_from, day <= span.date_to, *_picked(scope)
    )
    in_order = rows.order_by(day.asc(), model.id.asc())
    # 받는 사람이 도중에 끊어도 DB 에서 읽던 자리를 닫는다.
    with db.scalars(in_order.execution_options(yield_per=_CHUNK)) as found:
        yield from found
