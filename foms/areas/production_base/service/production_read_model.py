"""생산 첫 화면이 읽을 주문을 고르고 세우는 쿼리와, 주문별 첨부 수 · 제작 시작 시각 읽기."""

from __future__ import annotations

import logging
from typing import Any

from sqlalchemy import String, and_, bindparam, cast, exists, or_, text
from sqlalchemy import case as sql_case
from sqlalchemy.orm import Query

from foms.services.common.partner_order_filter import partner_order_clause
from foms.services.drawing_confirm_cleanup import (
    discount_superseded_drawing_rows,
    load_structured_data_by_order,
)
from foms.services.erp_permissions import build_mine_sql_filter, mine_membership_clause
from models import Order, ProductionRun

# 생산 첫 화면이 한 번에 읽는 주문 수의 기준. 일거리 주문은 넘어도 다 읽고, 남는 자리만 지난 주문으로 채운다.
PRODUCTION_KANBAN_MAX_ROWS = 300

# 제작 상태는 단계와 '지금 돌고 있는 생산 회차'가 있는지로 가른다.
# 컨펌 단계이거나 생산 단계인데 회차가 없으면 제작대기, 생산 단계에 회차가 있으면 제작중, 시공 단계면 제작완료다.
_BUCKET_WAIT_STAGES = ['고객컨펌', 'CONFIRM']
_BUCKET_PROD_STAGES = ['생산', 'PRODUCTION']
_BUCKET_DONE_STAGES = ['시공', 'CONSTRUCTION']

# 생산 화면이 기본으로 보는 단계. 단계 칸은 원문을 그대로 옮겨 담으므로 한글 값이 들어와도 빠지지 않게 함께 둔다.
# 캐시를 비우는 범위(dashboard_cache.PRODUCTION_SUMMARY_STAGE_CODES)와 같아야 한다. 다르면 옛 숫자가 화면에 남는다.
PRODUCTION_BASE_STAGE_CODES = ('고객컨펌', '생산', '시공', 'CONFIRM', 'PRODUCTION', 'CONSTRUCTION')


def current_production_run_exists() -> Any:
    """그 주문에 지금 돌고 있는 생산 회차가 있는지 묻는 EXISTS 식.

    부분 유니크 색인 ``uq_production_run_current`` 로 주문마다 한 행만 본다. 색인을 못 타게 되니 JSONB 조건은 넣지 않는다.
    """
    return exists().where(
        ProductionRun.order_id == Order.id, ProductionRun.is_current.is_(True)
    ).correlate(Order)


def build_production_orders_query(
    db: Any,
    user: Any,
    f_stage: str,
    f_q: str,
    erp_mine_only: bool,
    partner_org: str = '',
    stage_codes: tuple[str, ...] | None = None,
    stage_or: Any = None,
) -> Query:
    """생산 화면이 볼 ERP 주문을 거르는 쿼리(정렬 전). ``stage_codes`` 가 없으면 ``PRODUCTION_BASE_STAGE_CODES`` 를 본다.
    ``stage_or`` 는 단계가 달라도 들일 조건이다(단계 칸이 빈 AS 주문 등). 단계는 색인이 있는 ``erp_stage_code`` 로만 거른다.
    """
    _q = db.query(Order).filter(Order.active_filter(), Order.is_erp_order.is_(True))
    if partner_org:
        _q = _q.filter(partner_order_clause(partner_org))
    stage = Order.erp_stage_code.in_(list(stage_codes or PRODUCTION_BASE_STAGE_CODES))
    _q = _q.filter(stage if stage_or is None else or_(stage, stage_or))

    if f_stage:
        run = current_production_run_exists()
        if f_stage == '제작대기':
            _q = _q.filter(or_(
                Order.erp_stage_code.in_(_BUCKET_WAIT_STAGES),
                and_(Order.erp_stage_code.in_(_BUCKET_PROD_STAGES), ~run),
            ))
        elif f_stage == '제작중':
            _q = _q.filter(and_(Order.erp_stage_code.in_(_BUCKET_PROD_STAGES), run))
        elif f_stage == '제작완료':
            _q = _q.filter(Order.erp_stage_code.in_(_BUCKET_DONE_STAGES))

    if f_q:
        search_term = f"%{f_q}%"
        _q = _q.filter(
            or_(
                Order.customer_name.ilike(search_term),  # perf-ok: ix_orders_customer_name_trgm
                Order.phone.ilike(search_term),  # perf-ok: ix_orders_phone_trgm
                Order.address.ilike(search_term),  # perf-ok: ix_orders_address_trgm
                cast(Order.structured_data, String).ilike(search_term),  # perf-ok: ix_orders_structured_data_text_trgm
            )
        )

    if erp_mine_only and user:
        conds = build_mine_sql_filter(user)
        if conds:
            _q = _q.filter(mine_membership_clause(conds, scope_conds=[_q.whereclause]))
        else:
            _q = _q.filter(Order.id == -1)

    return _q


def _kpi_stage_label_from_erp_stage(stage: str, has_current_run: bool = False) -> str | None:
    """단계를 제작 상태 이름으로 바꾼다. 생산 단계는 돌고 있는 회차가 있으면 제작중, 없으면 제작대기다. 모르는 단계는 None."""
    if stage not in ('고객컨펌', '생산', '시공', 'CONFIRM', 'PRODUCTION', 'CONSTRUCTION'):
        return None
    if stage in ('CONFIRM', '고객컨펌'):
        return '제작대기'
    if stage in ('PRODUCTION', '생산'):
        return '제작중' if has_current_run else '제작대기'
    if stage in ('CONSTRUCTION', '시공'):
        return '제작완료'
    return None


def fetch_production_attachment_counts(db: Any, page_rows: list[Any]) -> dict[int, int]:
    att_counts: dict[int, int] = {}
    if not page_rows:
        return att_counts
    try:
        order_ids = [o.id for o in page_rows]
        # 직접 쓴 SQL 에는 지운 첨부를 빼 주는 ORM 공통 거르기가 걸리지 않아 여기서 뺀다
        stmt = text(
            "SELECT order_id, COUNT(*) AS cnt FROM order_attachments "
            "WHERE order_id = ANY(:order_ids) AND deleted_at IS NULL GROUP BY order_id"
        )
        stmt = stmt.bindparams(bindparam('order_ids', value=order_ids))
        rows = db.execute(stmt).fetchall()
        for r in rows:
            att_counts[int(r.order_id)] = int(r.cnt)
        # 새 도면으로 바뀐 옛 도면은 '도면' 탭 목록에서도 빠지므로 세지 않는다
        discount_superseded_drawing_rows(db, att_counts, load_structured_data_by_order(db, order_ids))
    except Exception as e:  # noqa: BLE001 — 첨부 수를 못 세어도 목록은 떠야 하니 로그만 남긴다.
        logging.getLogger(__name__).warning("att_counts query failed: %s", e)
    return att_counts


def fetch_production_current_run_starts(db: Any, page_rows: list[Any]) -> dict[int, Any]:
    """지금 돌고 있는 생산 회차가 있는 주문의 ``{주문 id: 시작 시각}``. 시각이 안 적혔으면 값이 None 이다.

    '내 공정' 탭에서 재단의 앞 공정 글(제작 시작 · 시각)에 쓴다. 쿼리는 한 번이고, 주문이 없으면 읽지 않는다.
    """
    if not page_rows:
        return {}
    ids = [o.id for o in page_rows]
    rows = (
        db.query(ProductionRun.order_id, ProductionRun.started_at)
        .filter(ProductionRun.order_id.in_(ids), ProductionRun.is_current.is_(True))
        .all()
    )
    return {int(r.order_id): r.started_at for r in rows}


def apply_production_dashboard_sort(_q: Query, sort: str, sort_dir: str) -> Query:
    """생산 목록을 세운다. 기본은 시공일 빠른 순이고, 날이 같으면 나중에 만든 주문이 앞이다.

    ``sort`` 가 실측일이나 시공일이면 그 칸과 ``sort_dir`` 로 세우고, 날이 없거나 빈 글인 주문은 맨 뒤로 보낸다.
    기본 순서에서는 NULL 만 뒤로 가고 빈 글은 맨 앞에 온다.
    """
    sort_column = {
        'measure_date': Order.erp_measurement_date,
        'construction_date': Order.erp_construction_date,
    }.get(sort)
    if sort_column is None:
        return _q.order_by(Order.erp_construction_date.asc().nulls_last(), Order.created_at.desc())
    blank_last = sql_case((sort_column.is_(None), 1), ((sort_column == ''), 1), else_=0)
    return _q.order_by(
        blank_last.asc(),
        sort_column.desc() if sort_dir == 'desc' else sort_column.asc(),
        Order.created_at.desc(),
    )
