"""현황판 위쪽 숫자와 첨부 · 담당 표시를 셈한다."""

from __future__ import annotations

import datetime

from sqlalchemy import and_, func, or_
from sqlalchemy import case as sql_case

from foms.areas.board.service.tower_rules import _sched_any
from foms.services.common.business_calendar import business_days_until
from foms.services.datetime_kst import now_utc_naive
from foms.services.drawing_confirm_cleanup import discount_superseded_drawing_rows
from foms.services.erp_display import _erp_get_stage, get_today_kst
from foms.services.erp_policy import STAGE_NAME_TO_CODE, STAGE_SQL_FILTER_MAP
from foms.services.integrations.naver_commerce.constants import (
    OWNER_USERNAME,
    SOURCE_MARKER,
)
from models import Order, OrderAssignment, User


def _business_alert_date_values(
    today_date: datetime.date,
    *,
    max_business_days: int,
    calendar_window_days: int,
) -> list[str]:
    """Return date strings matching the existing business-day alert rule."""
    values: list[str] = []
    for offset in range(calendar_window_days + 1):
        value = today_date + datetime.timedelta(days=offset)
        days_until = business_days_until(value.isoformat(), today=today_date)
        if days_until is not None and 0 <= days_until <= max_business_days:
            values.append(value.isoformat())
    return values


def compute_orders_summary_slice(stats_query):
    """주문 대시보드 summary(KPIs/process_steps) 집계 (구 _compute_orders_summary_slice).

    Batch 2a-3: 라우트 캐시 슬라이스 compute closure를 read-model로 분리(동작 보존).
    cache 키·fingerprint·get_or_compute는 라우트가 유지하고, 이 함수는 캐시 미스 시
    `stats_query`(=_q_stats, f_stage/f_urgent 적용 전 집계용)로 동일 결과를 산출한다.

    Args:
        stats_query: order_by 제거된 집계용 base query(_q_stats).

    Returns:
        {"kpis": {...}, "process_steps": [...]} — 원본 closure와 동일 형태.
    """
    kpis = {'urgent_count': 0, 'measurement_d4_count': 0, 'construction_d3_count': 0, 'production_d2_count': 0, 'drawing_overdue_count': 0, 'today_count': 0}
    step_stats = {k: {'count': 0, 'overdue': 0, 'imminent': 0} for k in [
        '주문접수', '실측', '도면', '고객컨펌', '생산', '시공', 'CS', '완료', 'AS처리'
    ]}

    # Phase D: 플랫 컬럼을 활용한 집계 (NULL은 주문접수로 기본 분류)
    stage_bucket_expr = sql_case(
        (Order.erp_stage_code.is_(None), '주문접수'),
        (Order.erp_stage_code.in_([s.strip('"\'') for s in STAGE_SQL_FILTER_MAP.get('주문접수', [])]), '주문접수'),
        (Order.erp_stage_code.in_([s.strip('"\'') for s in STAGE_SQL_FILTER_MAP.get('실측', [])]), '실측'),
        (Order.erp_stage_code.in_([s.strip('"\'') for s in STAGE_SQL_FILTER_MAP.get('도면', [])]), '도면'),
        (Order.erp_stage_code.in_([s.strip('"\'') for s in STAGE_SQL_FILTER_MAP.get('고객컨펌', [])]), '고객컨펌'),
        (Order.erp_stage_code.in_([s.strip('"\'') for s in STAGE_SQL_FILTER_MAP.get('생산', [])]), '생산'),
        (Order.erp_stage_code.in_([s.strip('"\'') for s in STAGE_SQL_FILTER_MAP.get('시공', [])]), '시공'),
        (Order.erp_stage_code.in_([s.strip('"\'') for s in STAGE_SQL_FILTER_MAP.get('CS', [])]), 'CS'),
        (Order.erp_stage_code.in_([s.strip('"\'') for s in STAGE_SQL_FILTER_MAP.get('완료', [])]), '완료'),
        (Order.erp_stage_code.in_([s.strip('"\'') for s in STAGE_SQL_FILTER_MAP.get('AS처리', [])]), 'AS처리'),
        else_='기타'
    )

    today_date = get_today_kst()
    today_iso = today_date.isoformat()
    measurement_d4_dates = _business_alert_date_values(
        today_date,
        max_business_days=4,
        calendar_window_days=12,
    )
    construction_d3_dates = _business_alert_date_values(
        today_date,
        max_business_days=3,
        calendar_window_days=10,
    )
    production_d2_dates = _business_alert_date_values(
        today_date,
        max_business_days=2,
        calendar_window_days=10,
    )
    # 시공 임박은 일정 표(시공일 전부)로 센다 — 줄 배지 · 필터 목록과 같은 주문이 수에 든다.
    construction_d3_filter = _sched_any('construction', construction_d3_dates)
    production_d2_filter = and_(
        _sched_any('construction', production_d2_dates),
        or_(Order.erp_stage_code.is_(None), Order.erp_stage_code != 'CONSTRUCTION'),
    )
    imminent_filter = or_(
        Order.erp_measurement_date.in_(measurement_d4_dates),
        construction_d3_filter,
        production_d2_filter,
    )

    drawing_overdue_cutoff = now_utc_naive() - datetime.timedelta(hours=48)
    drawing_overdue_filter = and_(
        Order.erp_stage_code.in_(['DRAWING', 'CONFIRM']),
        Order.erp_stage_updated_at.isnot(None),
        Order.erp_stage_updated_at <= drawing_overdue_cutoff,
    )

    summary_rows = (
        stats_query
        .with_entities(
            stage_bucket_expr.label('bucket'),
            func.count(Order.id).label('cnt'),
            func.coalesce(func.sum(sql_case((Order.erp_urgent == True, 1), else_=0)), 0).label('urgent_cnt'),
            func.coalesce(func.sum(sql_case((Order.erp_measurement_date.in_(measurement_d4_dates), 1), else_=0)), 0).label('measurement_d4_cnt'),
            func.coalesce(func.sum(sql_case((construction_d3_filter, 1), else_=0)), 0).label('construction_d3_cnt'),
            func.coalesce(func.sum(sql_case((production_d2_filter, 1), else_=0)), 0).label('production_d2_cnt'),
            func.coalesce(func.sum(sql_case((imminent_filter, 1), else_=0)), 0).label('imminent_cnt'),
            func.coalesce(func.sum(sql_case((drawing_overdue_filter, 1), else_=0)), 0).label('overdue_cnt'),
        )
        .group_by(stage_bucket_expr)
        .all()
    )
    kpis['today_count'] = (
        stats_query.filter(
            or_(
                Order.erp_measurement_date == today_iso,
                Order.erp_construction_date == today_iso,
            )
        ).count()
    )
    for row in summary_rows:
        kpis['urgent_count'] += int(row.urgent_cnt or 0)
        kpis['measurement_d4_count'] += int(row.measurement_d4_cnt or 0)
        kpis['construction_d3_count'] += int(row.construction_d3_cnt or 0)
        kpis['production_d2_count'] += int(row.production_d2_cnt or 0)
        # 도면 지연(drawing_overdue) 전체 합계 — overdue_cnt 는 이미 summary_rows 집계에
        # 존재(step_stats['overdue'] 와 동일 소스). DRAWING/CONFIRM 버킷만 비영(0)이라 전 버킷
        # 합산이 곧 전체 도면 지연 건수(신규 쿼리 없음, urgent_count 등과 동일 패턴).
        kpis['drawing_overdue_count'] += int(row.overdue_cnt or 0)
        if row.bucket in step_stats:
            step_stats[row.bucket]['count'] = int(row.cnt or 0)
            step_stats[row.bucket]['imminent'] = int(row.imminent_cnt or 0)
            step_stats[row.bucket]['overdue'] = int(row.overdue_cnt or 0)

    process_steps = [
        {'label': '주문접수', **step_stats['주문접수']},
        {'label': '실측', **step_stats['실측']},
        {'label': '도면', **step_stats['도면']},
        {'label': '고객컨펌', **step_stats['고객컨펌']},
        {'label': '생산', **step_stats['생산']},
        {'label': '시공', **step_stats['시공']},
        {'label': 'CS', **step_stats['CS']},
        {'label': '완료', **step_stats['완료']},
        {'label': 'AS처리', **step_stats['AS처리']},
    ]
    return {"kpis": kpis, "process_steps": process_steps}


def compute_orders_attachment_assignee_maps(db, page_orders, page_sds):
    """주문 대시보드 첨부 수/담당자 맵 (구 _compute_orders_attachment_assignee_maps).

    Batch 2a-4: 라우트 캐시 슬라이스 compute closure를 read-model로 분리(동작 보존).
    cache 키·fingerprint·get_or_compute는 라우트가 유지하고, 이 함수는 캐시 미스 시
    현재 페이지(page_orders, 50건)에 대해 att_counts/user_map을 동일하게 산출한다.

    Args:
        db: 요청 스코프 DB 세션.
        page_orders: 현재 페이지 Order 객체 리스트(표시용 50건).
        page_sds: order_id -> structured_data dict 맵.

    Returns:
        {"att_counts": {str(order_id): cnt}, "user_map": {str(user_id): name}}
        — JSON 직렬화 호환을 위해 키는 str(원본과 동일).
    """
    # att_counts: 50건만 배치 조회 (원래 1000건 → 50건)
    att_counts: dict[int, int] = {}
    if page_orders:
        try:
            from sqlalchemy import func

            from models import OrderAttachment
            order_ids = [o.id for o in page_orders]
            rows = db.query(OrderAttachment.order_id, func.count(OrderAttachment.id).label('cnt')) \
                     .filter(OrderAttachment.order_id.in_(order_ids)) \
                     .group_by(OrderAttachment.order_id).all()
            for r in rows:
                att_counts[int(r.order_id)] = int(r.cnt)
            # R3: 교체된 옛 도면 행은 목록 API 처럼 세지 않는다(📎N == 눌러 연 목록).
            discount_superseded_drawing_rows(db, att_counts, {o.id: page_sds.get(o.id) for o in page_orders})
        except Exception as e:
            import logging
            logging.getLogger(__name__).warning("att_counts query failed: %s", e)
            att_counts = {}

    # user_map: 50건 assignee만 조회 (원래 1000건 전체 → 50건으로 절감)
    all_assignee_ids: set[int] = set()
    for o in page_orders:
        sd = page_sds[o.id]
        stage = _erp_get_stage(o, sd)
        stage_key = stage if isinstance(stage, str) else ''
        stage_code = STAGE_NAME_TO_CODE.get(stage_key, stage_key)
        if stage_code in ('MEASURE', 'DRAWING', 'CONFIRM'):
            assignments = sd.get('assignments') or {}
            if stage_code in ('MEASURE', 'CONFIRM'):
                uids = assignments.get('sales_assignee_user_ids') or []
            else:
                uids = assignments.get('drawing_assignee_user_ids') or []
                if not uids:
                    for a in ((assignments.get('drawing_assignees') or []) + (sd.get('drawing_assignees') or [])):
                        if isinstance(a, dict) and a.get('id'):
                            uids.append(a['id'])
            for uid in uids:
                try:
                    all_assignee_ids.add(int(uid))
                except (TypeError, ValueError):
                    pass
    user_map: dict[int, str] = {}
    if all_assignee_ids:
        users = db.query(User).filter(User.id.in_(all_assignee_ids)).all()  # perf-ok: assignee id.in_ from dashboard page
        for u in users:
            user_id = getattr(u, 'id', None)
            user_name = getattr(u, 'name', None)
            if isinstance(user_id, int) and isinstance(user_name, str) and user_name:
                user_map[user_id] = user_name
    # JSON 키는 str — 역직렬화 후 int 복원
    return {
        "att_counts": {str(k): v for k, v in att_counts.items()},
        "user_map": {str(k): v for k, v in user_map.items()},
    }


def compute_unassigned_intake_order_ids(db, page_orders, page_sds) -> set[int]:
    """현재 페이지에서 **미배정 보류함이 아직 owner 인** 주문 id 집합.

    외부 채널 수집 주문(``structured_data['source']``)은 실존 영업사원 대신 보류함 계정을
    owner 로 달고 들어온다. 대시보드 '담당' 칸에 그 계정 이름이 그대로 뜨면 사람이 배정된
    것처럼 보이므로, 여기서 뽑은 id 에 한해 '담당 미지정' 뱃지를 대신 띄운다.

    owner 의 SSOT 는 ``OrderAssignment``(active SALES) 다 — ``structured_data`` 투영이
    아니다. 배정 교체 즉시 뱃지가 사라져야 하므로 캐시 blob 에 넣지 않고 요청마다 계산한다.
    수집 주문이 한 건도 없는 페이지에서는 **쿼리를 아예 내지 않는다**(평상시 비용 0).

    Args:
        db: 요청 스코프 DB 세션.
        page_orders: 현재 페이지 Order 객체 리스트.
        page_sds: order_id -> structured_data dict 맵.

    Returns:
        set[int]: 보류함이 owner 인 주문 id. 계정이 없으면 빈 집합.
    """

    candidate_ids = [
        o.id for o in page_orders
        if (page_sds.get(o.id) or {}).get("source") == SOURCE_MARKER
    ]
    if not candidate_ids:
        return set()

    owner = (
        db.query(User.id)
        .filter(User.username == OWNER_USERNAME)
        .first()
    )
    if owner is None:
        return set()

    rows = (
        db.query(OrderAssignment.order_id)
        .filter(
            OrderAssignment.order_id.in_(candidate_ids),  # perf-ok: 수집 주문 id.in_ from dashboard page
            OrderAssignment.domain == "SALES",
            OrderAssignment.active.is_(True),
            OrderAssignment.user_id == int(owner[0]),
        )
        .all()
    )
    return {int(r[0]) for r in rows}
