"""시공 화면이 볼 주문의 범위 — 협력사와 '내 것만'."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Query

from foms.areas.construction_home.schemas.page import PageAsk
from foms.services.common.partner_order_filter import partner_order_clause
from foms.services.erp_permissions import build_mine_sql_filter, mine_membership_clause
from models import Order


def visible_orders(db: Any, ask: PageAsk) -> Query:
    """이 사람이 볼 수 있는 주문의 바탕 조회. 숫자판과 목록이 함께 쓴다."""
    query = db.query(Order).filter(Order.dashboard_active_filter(days=60), Order.is_erp_order.is_(True),
                                   partner_order_clause(ask.partner_org))
    if not (ask.mine_only and ask.user):
        return query
    mine_conds = build_mine_sql_filter(ask.user)
    if not mine_conds:  # 내 것을 가릴 길이 없으면 모두가 아니라 아무것도 보이지 않는다
        return query.filter(Order.id == -1)
    return query.filter(mine_membership_clause(mine_conds, scope_conds=[query.whereclause]))


def find_focus_order(db: Any, ask: PageAsk) -> Any | None:
    """주소에 번호를 적어 연 주문 하나. 오래된 집도 연다."""
    return (
        db.query(Order)
        .filter(
            Order.id == ask.filters.focus_order_id,
            partner_order_clause(ask.partner_org),
            Order.active_filter(),
            Order.is_erp_order.is_(True),
        )
        .first()
    )


def only_order(db: Any, order_id: int) -> Query:
    """주문 하나로 좁힌 조회."""
    return db.query(Order).filter(Order.id == order_id)
