"""영업 직접 배송을 지도에 올릴 값 — DB 를 읽는 곳."""

from __future__ import annotations

from sqlalchemy import and_, or_
from sqlalchemy.orm import Session, load_only

from foms.services.as_dashboard_helpers import _erp_as_incomplete_condition, _has_text_value, _json_text_expr
from foms.services.as_dashboard_read_model import build_as_tab_query_conditions
from foms.services.common.partner_order_filter import partner_order_clause
from models import Order


def _dialect_name(db: Session) -> str:
    """세션 바인드의 dialect 이름을 소문자로 반환한다('postgresql'/'sqlite'/'').

    Args:
        db: SQLAlchemy 세션.

    Returns:
        dialect 이름(소문자). 바인드가 없으면 빈 문자열.
    """
    bind = db.get_bind() if hasattr(db, "get_bind") else None
    return ((bind.dialect.name or "") if bind and bind.dialect else "").lower()


def sales_delivery_orders(db: Session, *, limit: int, partner_org: str) -> list[Order]:
    """끝나지 않은 AS 가운데 영업 전달로 분류했거나 배정 링크가 있는 주문을 번호가 큰 것부터 읽는다.

    한 AS 에 전달과 방문이 섞이면 분류는 꺼 두고 배정만 거는 일이 있어, 분류만 보면 그 배정이 빠진다.
    """
    dialect_name = _dialect_name(db)
    conditions = build_as_tab_query_conditions(dialect_name=dialect_name)
    linked_condition = and_(
        _erp_as_incomplete_condition(),
        _has_text_value(_json_text_expr(
            "shipment", "sales_delivery_link", "status", dialect_name=dialect_name)),
    )
    query = (
        db.query(Order)
        .options(load_only(Order.id, Order.customer_name, Order.address, Order.phone, Order.structured_data))
        .filter(Order.active_filter(), partner_order_clause(partner_org),
                or_(conditions["sales_delivery_condition"], linked_condition))
        .order_by(Order.id.desc())
    )
    return query.limit(limit).all()
