"""현황판 목록과 위쪽 숫자에 쓸 주문을 고른다."""

from __future__ import annotations

import datetime
from typing import Any

from sqlalchemy.orm import Query

from foms.areas.board.queries.orders import (
    board_orders,
    in_stage_and_alert,
    in_status_and_team,
    sort_order,
)
from foms.areas.board.schemas.filters import OrdersDashboardFilters
from foms.areas.board.service.risk import build_risk_order_ids
from foms.areas.board.service.summary import late_conditions
from foms.services.erp_display import get_today_kst
from foms.services.order_hold.access import enabled as is_order_hold_on
from foms.services.order_hold.listing_queries import in_hold
from models import Order


def build_orders_dashboard_queries(
    db: Any, current_user: Any, is_admin: bool, filters: OrdersDashboardFilters,
) -> tuple[Query, Query, datetime.date, str]:
    """목록과 위쪽 숫자를 읽을 쿼리를 만든다.

    위쪽 숫자는 단계 · 긴급 · 알림을 고르기 전의 주문으로 센다. 그래야 단계를 골라도 다른 단계의 수가 남는다.

    Args:
        db: DB 세션.
        current_user: 보는 사람. 없을 수 있다.
        is_admin: 관리자는 팀을 골라도 단계를 가리지 않는다.
        filters: 주소에서 읽은 값.

    Returns:
        (줄 세운 목록 쿼리, 숫자를 셀 쿼리, 오늘, 오늘을 적은 글)
    """
    today = get_today_kst()
    today_iso = today.isoformat()
    found = board_orders(db, current_user, filters, today_iso)
    if filters.risk:
        found = found.filter(Order.id.in_(build_risk_order_ids(db, current_user, filters.risk)))
    found = in_status_and_team(found, filters.status, '' if is_admin else filters.team)
    listed = in_stage_and_alert(db, found, filters, today)
    if is_order_hold_on():
        listed = in_hold(listed, filters, late_conditions(today))
    return listed.order_by(*sort_order(filters)), found.order_by(None), today, today_iso
