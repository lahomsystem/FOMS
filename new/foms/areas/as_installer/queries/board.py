"""AS 기사 목록에 쓸 주문 칸을 읽는다."""

from __future__ import annotations

from typing import Any

from sqlalchemy import or_

from foms.services.as_dashboard_helpers import (
    _as_visit_date_expr,
    _erp_as_completed_condition,
    _erp_as_incomplete_condition,
    _json_text_expr,
    _sales_delivery_expr,
    _sales_delivery_true_filter,
    erp_as_scope_condition,
)
from models import Order

#: 목록이 읽는 structured_data 칸(통째로 읽지 않는다) — (결과 이름, JSON 경로).
BOARD_PATHS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("sd_customer_name", ("parties", "customer", "name")),
    ("address_full", ("site", "address_full")),
    ("workers", ("shipment", "construction_workers")),
    ("as_content", ("shipment", "as_content")),
    ("as_log", ("shipment", "as_log")),
    ("as_visit", ("schedule", "as_visit")),
    ("as_lifecycle", ("as_lifecycle",)),
)


def board_records(db: Any, *, state: str, start: str, end: str, today: str) -> list[dict[str, Any]]:
    """목록에 나올 주문들의 칸. 쿼리 1번이고, 주문 문서는 :data:`BOARD_PATHS` 의 칸만 읽는다.

    Args:
        db: 세션.
        state: ``done`` 이면 그 주에 끝낸 것, 아니면 못 끝낸 것(그 주 방문 · 날짜 미정 · 오늘 전 방문).
        start: 그 주의 첫날 ``YYYY-MM-DD``.
        end: 그 주의 마지막 날 ``YYYY-MM-DD``.
        today: 오늘(KST) ``YYYY-MM-DD``.
    """
    dialect = db.get_bind().dialect.name
    columns = [Order.id, Order.customer_name, Order.address, Order.as_completed_date]
    columns += [_json_text_expr(*path, dialect_name=dialect).label(key) for key, path in BOARD_PATHS]
    query = db.query(*columns).filter(Order.active_filter(), erp_as_scope_condition())
    if state == "done":
        query = query.filter(_erp_as_completed_condition(), Order.as_completed_date >= start,
                             Order.as_completed_date <= end)
    else:
        visit = _as_visit_date_expr(dialect_name=dialect)
        query = query.filter(
            _erp_as_incomplete_condition(),
            ~_sales_delivery_true_filter(_sales_delivery_expr(dialect_name=dialect)),
            or_(visit == "", visit < today, visit.between(start, end)),
        )
    return [dict(record._mapping) for record in query.all()]
