"""현황판 목록에 올릴 주문을 DB 에서 찾는다."""

from __future__ import annotations

import datetime
from typing import Any

from sqlalchemy import and_, false, or_
from sqlalchemy import case as sql_case
from sqlalchemy.orm import Query, aliased

from foms.areas.board.queries.days import _measure_on, _sched_any
from foms.areas.board.schemas.filters import OrdersDashboardFilters
from foms.services.common.partner_order_filter import partner_order_clause
from foms.services.datetime_kst import now_utc_naive
from foms.services.erp_dashboard_search import (
    erp_order_dashboard_search_predicate,
    search_query_tokens,
    visible_order_search_clause,
)
from foms.services.erp_permissions import build_mine_sql_filter, mine_membership_clause
from foms.services.erp_policy import (
    STAGE_NAME_TO_CODE,
    STAGE_SQL_FILTER_MAP,
    STAGES_REQUIRING_TEAM,
)
from foms.services.order_hold.listing_queries import check_date_order
from foms.services.shipment_dashboard_helpers import shipment_as_visit_condition
from models import Order, OrderScheduleDate

BOARD_DAYS = 60  # 끝난 지 이보다 오래된 주문은 현황판에 나오지 않는다.

_DATE_HEADER_SORT_COLUMNS = {
    'measure_date': Order.erp_measurement_date,
    'construction_date': Order.erp_construction_date,
}
# 챙길 일로 들어오면 가장 급한 주문이 위에 온다.
_RISK_SORT_COLUMNS = {
    'construction_unready': Order.erp_construction_date,
    'balance_due': Order.erp_construction_date,
    'measure_unassigned': Order.erp_measurement_date,
    'drawing_stalled': Order.erp_stage_updated_at,
}
_STAGE_SORT_COLUMNS = {
    'MEASURE': Order.erp_measurement_date,
    'CONSTRUCTION': Order.erp_construction_date,
}
# 며칠 앞의 시공까지 후보로 읽는가. 쉬는 날을 뺀 날수는 읽은 뒤에 다시 가린다.
_CONSTRUCTION_ALERT_DAYS = {'construction_d3': 10, 'production_d2': 8}


def board_orders(db: Any, current_user: Any, filters: OrdersDashboardFilters, today_iso: str) -> Query:
    """현황판에 나오는 주문을 찾는 글 · 내 주문 · 고른 날로 좁힌다."""
    found = db.query(Order).filter(
        Order.dashboard_active_filter(days=BOARD_DAYS),
        Order.is_erp_order.is_(True),
        partner_order_clause(filters.partner_org),
    )
    if filters.q:
        found = found.filter(
            erp_order_dashboard_search_predicate(
                f"%{filters.q}%",
                include_structured_data_blob=False,
                customer_contact_only=True,
            )
        )
    if filters.mine and current_user:
        mine = build_mine_sql_filter(current_user)
        if mine:
            found = found.filter(mine_membership_clause(mine, scope_conds=[found.whereclause]))
    if filters.today == '1':
        found = found.filter(or_(*_visits_on(db, today_iso)))
    if filters.date:
        found = found.filter(_field_on(db, filters.field, filters.date))
    return found


def in_status_and_team(found: Query, status: str, team: str) -> Query:
    """접수 상태와 팀이 맡은 단계로 좁힌다. 빈 글이면 가리지 않는다."""
    if status:
        found = found.filter(Order.status == status)
    stages = STAGES_REQUIRING_TEAM.get(team) if team else None
    return found if stages is None else found.filter(_in_stages(stages))


def in_stage_and_alert(db: Any, found: Query, filters: OrdersDashboardFilters, today: datetime.date) -> Query:
    """단계 · 긴급 · 알림 · 오늘 할 일로 좁힌다. 위쪽 숫자를 셀 때는 쓰지 않는 조건이다."""
    stages = STAGE_SQL_FILTER_MAP.get(filters.effective_stage) if filters.effective_stage else None
    if stages:
        found = found.filter(_in_stages(stages))
    if filters.urgent == '1':
        found = found.filter(Order.erp_urgent == True)
    found = found.filter(*_alert_conditions(filters.alert_type, today))
    if filters.today == '1':
        today_iso = today.isoformat()
        measured, constructed, as_visit = _visits_on(db, today_iso)
        found = found.filter(or_(measured, constructed, Order.received_date == today_iso, as_visit))
    return found


def sort_order(filters: OrdersDashboardFilters) -> list[Any]:
    """줄 세우는 차례. 날짜 머리를 누른 것이 먼저고 보류의 확인일, 챙길 일, 단계가 그다음이다.

    실측이나 시공이 여러 날인 주문은 첫날로 줄을 세운다.
    """
    newest = Order.created_at.desc()
    header = _DATE_HEADER_SORT_COLUMNS.get(filters.sort)
    if header is not None:
        blank_last = sql_case((header.is_(None), 1), ((header == ''), 1), else_=0)
        return [blank_last.asc(), header.desc() if filters.sort_dir == 'desc' else header.asc(), newest]
    if filters.hold:
        return [check_date_order(), newest]
    if filters.risk:
        urgent = _RISK_SORT_COLUMNS.get(filters.risk)
        return [newest] if urgent is None else [urgent.asc().nullslast(), newest]
    stage = STAGE_NAME_TO_CODE.get(filters.effective_stage, filters.effective_stage)
    day = _STAGE_SORT_COLUMNS.get(stage)
    return [newest] if day is None else [day.desc().nullslast(), newest]


def count_orders_off_board(db: Any, words: str, partner_org: str) -> int:
    """찾는 글에 걸리지만 현황판에는 나오지 않는 주문 수."""
    return db.query(Order.id).filter(
        Order.active_filter(),
        *(visible_order_search_clause(word) for word in search_query_tokens(words)),
        partner_order_clause(partner_org),
        and_(Order.is_erp_order.is_(True), Order.dashboard_active_filter(days=BOARD_DAYS)).is_not(True),
    ).count()


def _as_visit_order_id_query(db, date_iso: str):
    as_order = aliased(Order)
    return (
        db.query(OrderScheduleDate.order_id)
        .join(as_order, as_order.id == OrderScheduleDate.order_id)
        .filter(
            shipment_as_visit_condition(OrderScheduleDate.kind, as_order),
            OrderScheduleDate.date == date_iso,
        )
    )


def _visits_on(db: Any, day: str) -> tuple[Any, Any, Any]:
    """그날 실측 · 시공 · AS 방문인지 가리는 조건 셋."""
    return (
        _measure_on([day]),
        _sched_any('construction', [day]),
        Order.id.in_(_as_visit_order_id_query(db, day)),
    )


def _field_on(db: Any, field: str, day: str) -> Any:
    measured, constructed, as_visit = _visits_on(db, day)
    chosen = {'measure': measured, 'construction': constructed, 'as': as_visit}.get(field)
    return or_(measured, constructed, as_visit) if chosen is None else chosen


def _in_stages(stages: Any) -> Any:
    """단계 표에는 이름이 따옴표째 들어 있어 떼고 견준다."""
    if not stages:
        return false()
    return Order.erp_stage_code.in_([stage.strip('"\'') for stage in stages])


def _alert_conditions(alert_type: str, today: datetime.date) -> list[Any]:
    if alert_type == 'drawing_overdue':
        return [
            Order.erp_stage_code.in_(['DRAWING', 'CONFIRM']),
            Order.erp_stage_updated_at.isnot(None),
            Order.erp_stage_updated_at <= now_utc_naive() - datetime.timedelta(hours=48),
        ]
    if alert_type == 'measurement_d4':
        return [
            Order.erp_measurement_date.isnot(None),
            Order.erp_measurement_date >= today.isoformat(),
            Order.erp_measurement_date <= (today + datetime.timedelta(days=12)).isoformat(),
        ]
    days = _CONSTRUCTION_ALERT_DAYS.get(alert_type)
    if days is None:
        return []
    window = [(today + datetime.timedelta(days=i)).isoformat() for i in range(days + 1)]
    conditions = [_sched_any('construction', window)]
    if alert_type == 'production_d2':
        conditions.append(Order.erp_stage_code != 'CONSTRUCTION')
    return conditions
