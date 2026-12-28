"""현황판 한 쪽과 태블릿 옆 창이 읽는 주문."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Query, Session, scoped_session

from foms.services.auth.freelancer_lists import freelancer_mine_sql_filter
from foms.services.common.partner_order_filter import partner_order_clause
from models import Order

Db = Session | scoped_session


def orders_on_page(found: Query, page: int, page_size: int) -> list[Order]:
    """찾은 주문에서 `page` 쪽(1부터)에 나올 주문만 읽는다."""
    return found.offset((page - 1) * page_size).limit(page_size).all()


def linked_order(db: Db, order_id: int, partner_org: str, freelancer: Any) -> Order | None:
    """검색 카드로 찾아온 주문 하나를 읽는다. 끝난 지 오래된 주문도 나온다.

    Args:
        db: DB 세션.
        order_id: 찾는 주문.
        partner_org: 고른 협력사. 빈 글이면 가리지 않는다.
        freelancer: 보는 사람이 프리랜서면 그 사용자. 자기와 이어진 주문만 나온다. 아니면 `None`.
    """
    own = freelancer_mine_sql_filter(freelancer) if freelancer else []
    return db.query(Order).filter(
        Order.id == order_id, Order.active_filter(), Order.is_erp_order.is_(True), partner_order_clause(partner_org), *own,
    ).first()


def order_for_sheet(db: Db, order_id: int) -> Order | None:
    """태블릿 옆 창에 띄울 주문. 휴지통에 있으면 `None` 이다."""
    return db.query(Order).filter(Order.id == order_id, Order.not_deleted_filter()).first()
