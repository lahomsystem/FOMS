"""주문 목록에 보일 주문을 DB 에서 읽는다."""

from __future__ import annotations

from typing import Any

from sqlalchemy import String, or_

from foms.areas.order_list.schemas import ListFilter
from foms.services.common.partner_order_filter import partner_order_clause
from foms.services.erp_dashboard_search import erp_order_dashboard_search_predicate
from models import Order

#: 글이 아니라서 글로 바꾼 뒤에 견주는 칸.
_NUMBER_COLUMNS = frozenset({"id", "payment_amount"})


def page_of_orders(db: Any, wanted: ListFilter, per_page: int) -> tuple[int, list[Order]]:
    """거른 주문이 모두 몇 건인지와, 보려는 쪽의 주문을 새 번호부터 읽는다."""
    query = db.query(Order).filter(Order.active_filter(), partner_order_clause(wanted.partner))
    query = query.filter(*_stage_and_region(wanted))
    if wanted.search:
        query = query.filter(_search_clause(f"%{wanted.search}%"))
    query = query.filter(*(_column_clause(name, value) for name, value in wanted.columns.items() if value))
    query = query.order_by(Order.id.desc())
    total = query.count()
    return total, query.offset((wanted.page - 1) * per_page).limit(per_page).all()


def _stage_and_region(wanted: ListFilter) -> list[Any]:
    clauses = []
    if wanted.status and wanted.status != "ALL":
        clauses.append(Order.status == wanted.status)
    if wanted.region in ("metro", "regional"):
        clauses.append(Order.is_regional == (wanted.region == "regional"))
    return clauses


def _search_clause(term: str) -> Any:
    """검색 글이 화면에 보이는 칸 가운데 하나에라도 들어 있는지 본다."""
    return or_(
        erp_order_dashboard_search_predicate(term, include_structured_data_blob=False),
        Order.received_date.like(term),
        Order.received_time.like(term),
        Order.options.like(term),
        Order.notes.like(term),
        Order.status.like(term),
        Order.measurement_date.like(term),
        Order.measurement_time.like(term),
        Order.scheduled_date.like(term),
        Order.completion_date.like(term),
    )


def _column_clause(name: str, value: str) -> Any:
    column = getattr(Order, name)
    return (column.cast(String) if name in _NUMBER_COLUMNS else column).like(f"%{value}%")
