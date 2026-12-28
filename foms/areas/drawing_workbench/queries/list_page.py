"""도면 작업실 목록에 올릴 주문을 보는 사람의 범위 안에서 읽는다."""

from __future__ import annotations

from typing import Any

from sqlalchemy import and_

from foms.areas.drawing_workbench.queries.read_model import (
    count_confirmed_drawing_orders,
    fetch_drawing_seed_order_ids,
    with_unassigned,
)
from foms.services.common.partner_order_filter import partner_order_clause
from foms.services.erp_dashboard_search import visible_order_search_clause
from foms.services.erp_permissions import build_mine_sql_filter, mine_membership_clause
from models import Order


def workbench_orders(db: Any, current_user: Any, *, partner_org: str, mine_only: bool, mine_scope: Any) -> Any:
    """협력사 거르개와 '내 것만'을 적용한 주문 쿼리. 아직 읽지는 않는다."""
    orders_query = (
        db.query(Order)
        .filter(Order.active_filter(), Order.is_erp_order.is_(True), partner_order_clause(partner_org))
    )
    if not mine_only:
        return orders_query
    mine_clause = with_unassigned(
        current_user, mine_membership_clause(build_mine_sql_filter(current_user, scope=mine_scope)))
    return orders_query.filter(mine_clause if mine_clause is not None else Order.id == -1)


def order_search_clause(tokens: list[str]) -> Any:
    """낱말이 모두 들어 있는 주문을 고르는 조건. 낱말이 없으면 None."""
    return and_(*[visible_order_search_clause(token) for token in tokens]) if tokens else None


def read_queue(orders_query: Any, *, include_confirmed: bool, as_search_clause: Any) -> dict[str, Any]:
    """목록에 올릴 주문 번호와 누적 완료 수. 함께 캐시에 두어 요청마다 따로 세지 않는다."""
    return {
        "order_ids": fetch_drawing_seed_order_ids(
            orders_query, include_confirmed=include_confirmed, as_search_clause=as_search_clause
        ),
        "confirmed_count": count_confirmed_drawing_orders(orders_query),
    }


def find_focus_order(db: Any, order_id: int, partner_org: str) -> Order | None:
    """검색 카드가 짚은 주문. 지웠거나 협력사 거르개 밖이면 None."""
    return (
        db.query(Order)
        .filter(Order.id == order_id, Order.active_filter(), Order.is_erp_order.is_(True),
                partner_order_clause(partner_org))
        .first()
    )
