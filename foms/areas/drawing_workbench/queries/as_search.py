"""AS 도면을 시작할 주문을 DB 에서 찾는다."""

from __future__ import annotations

from typing import Any

from sqlalchemy import and_

from foms.areas.drawing_as.service.drawing import AS_DRAWING_STATUS_KEY
from foms.services.auth.freelancer_lists import freelancer_mine_sql_filter, is_list_freelancer
from foms.services.erp_dashboard_search import visible_order_search_clause
from models import Order


def ended_order_rows(db: Any, tokens: list[str], user: Any, *, limit: int) -> list[Any]:
    """낱말이 모두 맞는 주문의 번호 · 손님 이름 · 단계 · AS 도면 상태를 최근 것부터 준다.

    켜진 프리랜서에게는 연결 표에 있는 제 주문만 준다.
    """
    as_status = Order.structured_data[AS_DRAWING_STATUS_KEY].as_string().label("as_status")
    query = db.query(Order.id, Order.customer_name, Order.erp_stage_code, as_status)
    if user is not None and is_list_freelancer(user):
        query = query.filter(*freelancer_mine_sql_filter(user))
    return (
        query
        .filter(
            Order.active_filter(),
            Order.is_erp_order.is_(True),
            and_(*[visible_order_search_clause(tok) for tok in tokens]),
        )
        .order_by(Order.created_at.desc(), Order.id.desc())
        .limit(limit)
        .all()
    )
