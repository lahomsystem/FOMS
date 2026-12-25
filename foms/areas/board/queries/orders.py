"""현황판 목록에 올릴 주문을 DB 에서 찾는다."""

from __future__ import annotations

import datetime

from flask import request, url_for
from sqlalchemy import and_, false, or_
from sqlalchemy import case as sql_case
from sqlalchemy.orm import aliased

from foms.areas.board.schemas.filters import OrdersDashboardFilters
from foms.areas.board.service.risk import build_risk_order_ids
from foms.areas.board.service.tower_rules import _measure_on, _sched_any
from foms.services.common.partner_order_filter import (
    partner_filter_args,
    partner_filter_value,
    partner_order_clause,
)
from foms.services.datetime_kst import now_utc_naive
from foms.services.erp_dashboard_search import (
    erp_order_dashboard_search_predicate,
    search_query_tokens,
    visible_order_search_clause,
)
from foms.services.erp_display import get_today_kst
from foms.services.erp_permissions import build_mine_sql_filter, mine_membership_clause
from foms.services.erp_policy import (
    STAGE_NAME_TO_CODE,
    STAGE_SQL_FILTER_MAP,
    STAGES_REQUIRING_TEAM,
)
from foms.services.foms_unified_search import is_chosung_query
from foms.services.shipment_dashboard_helpers import shipment_as_visit_condition
from models import Order, OrderScheduleDate

# 그리드 컬럼 헤더 정렬(실측일/시공일) → 정렬 대상 싱크 컬럼.
_DATE_HEADER_SORT_COLUMNS = {
    'measure_date': Order.erp_measurement_date,
    'construction_date': Order.erp_construction_date,
}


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


def build_orders_dashboard_queries(db, current_user, is_admin: bool, filters: OrdersDashboardFilters):
    """대시보드 base/stats 쿼리를 동작 보존으로 빌드한다.

    Args:
        db: 요청 스코프 DB 세션.
        current_user: 현재 사용자(없을 수 있음).
        is_admin: 관리자 여부(팀 필터 분기).
        filters: parse_orders_dashboard_filters 결과.

    Returns:
        (base_query, stats_query, today_date, today_iso)
        - base_query(`_q`): 페이지/카운트용 최종 필터·정렬 적용 쿼리.
        - stats_query(`_q_stats`): f_stage/f_urgent 적용 전 집계용(order_by 제거) 쿼리.
        - today_date, today_iso: 라우트 다운스트림(payload date 등) 호환용.
    """
    # Phase H: 대시보드 운영 화면은 최근 활성 데이터만 조회 (과거 완료건 제외)
    _q = db.query(Order).filter(Order.dashboard_active_filter(days=60), Order.is_erp_order.is_(True),
                                partner_order_clause(filters.partner_org))

    if filters.q:
        search_term = f"%{filters.q}%"
        _q = _q.filter(
            erp_order_dashboard_search_predicate(
                search_term,
                include_structured_data_blob=False,
                customer_contact_only=True,
            )
        )

    if filters.mine and current_user:
        # lazy import: erp_permissions canonical path (namespace 계약 + circular 회피, 원본 패턴 유지)
        mine_conds = build_mine_sql_filter(current_user)
        if mine_conds:
            _q = _q.filter(mine_membership_clause(mine_conds, scope_conds=[_q.whereclause]))

    today_date = get_today_kst()
    today_iso = today_date.isoformat()
    # 날짜 착지 술어는 타워 카운트와 동일하게 order_schedule_dates SSOT(_measure_on/_sched_any)
    # — 콤마 복수 실측/시공일 주문이 카드 카운트엔 잡히고 착지 리스트에선 빠지는 불일치 방지.
    if filters.today == '1':
        as_visit_ids = _as_visit_order_id_query(db, today_iso)
        _q = _q.filter(
            or_(
                _measure_on([today_iso]),
                _sched_any('construction', [today_iso]),
                Order.id.in_(as_visit_ids),
            )
        )

    # 특정 날짜 현장 큐 (주간 타일/현장 탭 '그날 전체'). field로 실측/시공/AS 한정.
    if filters.date:
        if filters.field == 'measure':
            _q = _q.filter(_measure_on([filters.date]))
        elif filters.field == 'construction':
            _q = _q.filter(_sched_any('construction', [filters.date]))
        elif filters.field == 'as':
            _q = _q.filter(Order.id.in_(_as_visit_order_id_query(db, filters.date)))
        else:
            as_visit_ids = _as_visit_order_id_query(db, filters.date)
            _q = _q.filter(
                or_(
                    _measure_on([filters.date]),
                    _sched_any('construction', [filters.date]),
                    Order.id.in_(as_visit_ids),
                )
            )

    # 위험 레이더 드릴다운: 카드와 동일 술어의 정확 id 집합으로 스코프.
    # _q_stats 복제 이전에 적용 → 칩·리스트·total이 모두 같은 집합(SSOT). 빈 집합이면 정상 0건.
    if filters.risk:
        _risk_ids = build_risk_order_ids(db, current_user, filters.risk)
        _q = _q.filter(Order.id.in_(_risk_ids))

    # v3→v2 이식(A4): CS 접수 상태 칩 필터(전체/보류/재확인). risk와 동일하게
    # _q_stats 복제 이전 적용 → 리스트·total·칩 카운트가 모두 같은 집합(SSOT).
    if filters.status:
        _q = _q.filter(Order.status == filters.status)

    # C. f_team SQL 필터
    if filters.team and not is_admin:
        team_stages = STAGES_REQUIRING_TEAM.get(filters.team)
        if team_stages is not None:
            if not team_stages:
                _q = _q.filter(false())
            else:
                # Phase D: 플랫 컬럼 사용 (따옴표 제거된 정규화 코드 배열로 변환)
                flat_target_stages = [s.strip('"\'') for s in team_stages]
                _q = _q.filter(Order.erp_stage_code.in_(flat_target_stages))

    # --- 분기 시점: 집계용 base query 복제 (f_stage, f_urgent 적용 전) ---
    _q_stats = _q.order_by(None)

    # A-1. f_stage SQL 필터
    if filters.effective_stage:
        target_stages = STAGE_SQL_FILTER_MAP.get(filters.effective_stage, [])
        if target_stages:
            flat_target_stages = [s.strip('"\'') for s in target_stages]
            _q = _q.filter(Order.erp_stage_code.in_(flat_target_stages))

    # A-2. f_urgent SQL 필터
    if filters.urgent == '1':
        _q = _q.filter(Order.erp_urgent == True)

    # B-4. D-day SQL 후보군 필터 (1차)
    if filters.alert_type in ('measurement_d4', 'construction_d3', 'production_d2', 'drawing_overdue'):
        today_date = get_today_kst()

        if filters.alert_type == 'drawing_overdue':
            drawing_cutoff = now_utc_naive() - datetime.timedelta(hours=48)
            _q = _q.filter(
                Order.erp_stage_code.in_(['DRAWING', 'CONFIRM']),
                Order.erp_stage_updated_at.isnot(None),
                Order.erp_stage_updated_at <= drawing_cutoff,
            )
        elif filters.alert_type == 'measurement_d4':
            cutoff = (today_date + datetime.timedelta(days=12)).isoformat()
            _q = _q.filter(
                Order.erp_measurement_date.isnot(None),
                Order.erp_measurement_date >= today_date.isoformat(),
                Order.erp_measurement_date <= cutoff
            )
        else:
            # 시공일이 여럿이면 평면 칸은 먼저 적힌 날뿐이다 — 일정 표의 어느 날이든 창 안이면 후보로 둔다.
            window = 10 if filters.alert_type == 'construction_d3' else 8
            window_dates = [(today_date + datetime.timedelta(days=i)).isoformat() for i in range(window + 1)]
            _q = _q.filter(_sched_any('construction', window_dates))
            if filters.alert_type == 'production_d2':
                _q = _q.filter(Order.erp_stage_code != 'CONSTRUCTION')

    if filters.today == '1':
        today_iso = get_today_kst().isoformat()
        as_visit_ids = _as_visit_order_id_query(db, today_iso)
        _q = _q.filter(
            or_(
                _measure_on([today_iso]),
                _sched_any('construction', [today_iso]),
                Order.received_date == today_iso,
                Order.id.in_(as_visit_ids),
            )
        )

    # 순수 DB 정렬: 실측/시공 단계 진입 시 해당 날짜 내림차순 정렬 우선
    # 컬럼 헤더 정렬(실측일/시공일)은 사용자가 명시로 누른 것이라 risk/stage 기본 정렬보다 우선한다.
    # 정렬 키는 싱크 컬럼(erp_*_date, String 'YYYY-MM-DD')이라 복수 일정 주문은 첫 날짜 기준이다
    # (risk 트리아지 정렬과 동일 규약). 빈 값은 항상 뒤로 보낸다.
    _header_sort_column = _DATE_HEADER_SORT_COLUMNS.get(filters.sort)
    if _header_sort_column is not None:
        _is_desc = getattr(filters, 'sort_dir', 'asc') == 'desc'
        _blank_last = sql_case((_header_sort_column.is_(None), 1), ((_header_sort_column == ''), 1), else_=0)
        _direction = _header_sort_column.desc() if _is_desc else _header_sort_column.asc()
        _q = _q.order_by(_blank_last.asc(), _direction, Order.created_at.desc())
    elif filters.risk:
        # P1 트리아지: 위험 착지는 마감/정체 오름차순(가장 급한 게 위). 페이지 경계도 동일 순서.
        if filters.risk in ('construction_unready', 'balance_due'):
            _q = _q.order_by(Order.erp_construction_date.asc().nullslast(), Order.created_at.desc())
        elif filters.risk == 'measure_unassigned':
            _q = _q.order_by(Order.erp_measurement_date.asc().nullslast(), Order.created_at.desc())
        elif filters.risk == 'drawing_stalled':
            _q = _q.order_by(Order.erp_stage_updated_at.asc().nullslast(), Order.created_at.desc())
        else:
            _q = _q.order_by(Order.created_at.desc())
    elif filters.effective_stage:
        _req_code = STAGE_NAME_TO_CODE.get(filters.effective_stage, filters.effective_stage)
        if _req_code == 'MEASURE':
            _q = _q.order_by(Order.erp_measurement_date.desc().nullslast(), Order.created_at.desc())
        elif _req_code == 'CONSTRUCTION':
            _q = _q.order_by(Order.erp_construction_date.desc().nullslast(), Order.created_at.desc())
        else:
            _q = _q.order_by(Order.created_at.desc())
    else:
        _q = _q.order_by(Order.created_at.desc())

    return _q, _q_stats, today_date, today_iso


def _history_more_link(db, f_q: str, dashboard_total: int):
    """Return {count, href} when history search finds orders the dashboard does not show."""
    if is_chosung_query(f_q):
        return None
    token_clauses = [visible_order_search_clause(tok) for tok in search_query_tokens(f_q)]
    extra = db.query(Order.id).filter(
        Order.active_filter(), *token_clauses,
        partner_order_clause(partner_filter_value(request)),
        and_(Order.is_erp_order.is_(True), Order.dashboard_active_filter(days=60)).is_not(True),
    ).count()
    if extra <= 0:
        return None
    target_args = {"q": f_q, "from_dashboard": "1", **partner_filter_args(request)}
    return {"count": extra, "href": url_for("erp_history.history_dashboard", **target_args)}
