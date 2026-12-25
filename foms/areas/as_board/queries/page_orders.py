"""AS 화면이 보여 줄 주문을 고르고 줄 세우는 조회."""

from __future__ import annotations

from typing import Any

from sqlalchemy import case

from foms.areas.as_board.queries.expr import (
    _erp_as_completed_condition,
    erp_as_scope_condition,
    erp_as_status_filter_condition,
)
from foms.areas.as_board.schemas.page_values import PER_PAGE
from foms.services.common.partner_order_filter import partner_order_clause
from foms.services.erp_permissions import build_mine_sql_filter, mine_membership_clause
from models import Order


def dialect_name_of(db: Any) -> str:
    """지금 쓰는 DB 의 종류('postgresql' · 'sqlite'). 알 수 없으면 빈 글자."""
    bind = db.get_bind() if hasattr(db, 'get_bind') else None
    return ((bind.dialect.name or '') if bind and bind.dialect else '').lower()


def board_orders(db: Any, *, partner: str, status_filter: str) -> Any:
    """협력사와 상태로 거른 AS 주문 조회."""
    base_query = db.query(Order).filter(Order.active_filter(), partner_order_clause(partner))
    base_query = base_query.filter(erp_as_scope_condition())
    status_condition = erp_as_status_filter_condition(status_filter) if status_filter else None
    return base_query if status_condition is None else base_query.filter(status_condition)


def only_mine(base_query: Any, current_user: Any) -> Any:
    """내가 맡은 주문만 남긴다. 내 것을 가릴 조건이 없는 사람에게는 한 건도 보이지 않는다."""
    conds = build_mine_sql_filter(current_user)
    if not conds:
        return base_query.filter(Order.id == -1)
    return base_query.filter(mine_membership_clause(conds, scope_conds=[base_query.whereclause]))


def find_board_order(db: Any, order_id: int) -> Order | None:
    """AS 가 있는 주문 하나. 지웠거나 AS 가 없으면 None."""
    return (
        db.query(Order)
        .filter(Order.active_filter())
        .filter(erp_as_scope_condition())
        .filter(Order.id == order_id)
        .first()
    )


def orders_in_tab(query: Any, tab: str, *, conditions: dict[str, Any], bucket_condition: Any = None) -> Any:
    """고른 탭의 주문만 남긴다. 미완료 탭에는 영업/택배가 빠지고, 요약 칩을 눌렀으면 그 묶음으로 더 좁힌다."""
    if tab == 'completed':
        return query.filter(_erp_as_completed_condition())
    if tab == 'sales_delivery':
        return query.filter(conditions["sales_delivery_condition"])
    query = query.filter(conditions["incomplete_non_sales_condition"])
    return query if bucket_condition is None else query.filter(bucket_condition)


def sort_orders(query: Any, *, sort_key: str, sort_dir: str, focus_order_id: int | None) -> Any:
    """날짜 칸 하나로 줄을 세운다. 짚어서 온 주문이 맨 앞이고, 날짜가 같으면 나중 주문이 앞이다."""
    # 방문일은 칸이 따로 없다. 표에 보이는 값과 같은 자리(schedule.as_visit.date)를 읽어 보이는 차례와 맞춘다.
    order_col = {
        'received': Order.as_received_date,
        'completed': Order.as_completed_date,
        'visit': Order.structured_data[('schedule', 'as_visit', 'date')].as_string(),
    }[sort_key]
    focus_first = [case((Order.id == focus_order_id, 0), else_=1)] if focus_order_id else []
    # 날짜가 빈 줄은 방향과 상관없이 뒤로 보낸다. 방문일과 완료일은 빈 값이 많아, 그러지 않으면 첫 쪽이 빈 줄로 찬다.
    blank_last = case((order_col.is_(None), 1), ((order_col == ''), 1), else_=0)
    by_date = order_col.desc() if sort_dir == 'desc' else order_col.asc()
    return query.order_by(*focus_first, blank_last.asc(), by_date.nullslast(), Order.id.desc())


def read_page_rows(query: Any, page: int) -> list[Order]:
    """한 쪽에 보일 주문."""
    return query.offset((page - 1) * PER_PAGE).limit(PER_PAGE).all()
