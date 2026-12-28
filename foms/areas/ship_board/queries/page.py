"""출고 일정판 한 화면이 읽을 주문을 고른다."""

from typing import Any

from sqlalchemy import or_
from sqlalchemy.orm import Query, load_only, selectinload

from foms.areas.ship_assign.service.order_days import shipment_as_visit_condition
from foms.areas.ship_board.queries.panel import (
    SHIPMENT_ROW_COLUMNS,
    erp_order_search_filter,
    dashboard_orders_only,
)
from foms.services.auth.freelancer_lists import freelancer_mine_sql_filter
from foms.services.common.partner_order_filter import partner_order_clause
from foms.services.shipment.remake_board import kind_condition as remake_kind_condition
from foms.services.shipment.search_list import trashed_only
from models import Order, OrderScheduleDate

#: 14일 패널 밖의 날을 볼 때 읽는 줄 수의 끝.
_FAR_ROWS_LIMIT = 500


def board_orders(db: Any, *, partner_org: str, freelancer: Any, search_q: str, trashed: bool = False) -> Query:
    """이 사람이 볼 수 있는 출고 주문. 화면이 읽는 목록은 모두 이 쿼리에서 나온다.

    Args:
        db: DB 세션.
        partner_org: 협력사 거르기 값.
        freelancer: 제 주문만 보는 프리랜서. 아니면 None.
        search_q: 검색어.
        trashed: 휴지통에 버린 주문만 고르나.
    """
    query = db.query(Order).filter(partner_order_clause(partner_org))
    if freelancer is not None:
        query = query.filter(*freelancer_mine_sql_filter(freelancer))
    query = erp_order_search_filter(query.filter(dashboard_orders_only()), search_q)
    return query.filter(trashed_only() if trashed else Order.active_filter())


def panel_orders(orders: Query, first_day: str, last_day: str) -> list[Order]:
    """14일 패널의 주문. 큰 주문 문서는 싣지 않는다 — 쓰는 줄에만 나중에 한꺼번에 채운다."""
    query = _with_schedule(orders).filter(OrderScheduleDate.date >= first_day, OrderScheduleDate.date <= last_day)
    return _newest_first(query, SHIPMENT_ROW_COLUMNS).all()


def far_rows(orders: Query, *, day: str | None, span: tuple[str, str] | None) -> list[Order]:
    """패널이 담지 못한 날(또는 기간)의 주문. 문서까지 함께 읽는다."""
    query = _with_schedule(orders)
    if span:
        query = query.filter(OrderScheduleDate.date >= span[0], OrderScheduleDate.date <= span[1])
    else:
        query = query.filter(OrderScheduleDate.date == day)
    return _newest_first(query, (*SHIPMENT_ROW_COLUMNS, Order.structured_data)).limit(_FAR_ROWS_LIMIT).all()


def _with_schedule(orders: Query) -> Query:
    """출고 화면에 서는 일정(AS 방문 · 시공 · 재시공 재방문)과 잇는다."""
    kind = OrderScheduleDate.kind
    return orders.join(OrderScheduleDate, Order.id == OrderScheduleDate.order_id).filter(
        or_(shipment_as_visit_condition(kind), kind == 'construction', remake_kind_condition(kind)))


def _newest_first(query: Query, columns: tuple) -> Query:
    """주문마다 한 번씩, 새 주문부터. 일정 줄은 한꺼번에 싣는다."""
    return (query.distinct(Order.id).options(load_only(*columns), selectinload(Order.schedule_dates))
            .order_by(Order.id.desc()))
