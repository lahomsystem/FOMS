"""ERP 생산 read-model — 생산 첫 화면 · 묘비 · 보드 상태 칸이 함께 쓰는 SQL 쿼리 빌드 · 단계 버킷 · 정렬 · 첨부 수.

옛 생산 보드(``/erp/production/dashboard``, 2026-11-27 지움)에서 갈라 나온 모듈이다. 그 보드만 쓰던 숫자판 캐시 ·
페이지 넘김 · 조각 캐시 키는 보드와 함께 지웠다(설계서 2026-11-27-production-legacy-board-removal §6-1).
``build_production_orders_query`` 의 ``f_stage`` · ``f_q`` 갈래는 서명을 지키려 남긴다(§13).
row DTO 조립/표시는 production_dashboard_display가 담당한다(한 슬라이스 한 경계).
flat 모듈(subpackage __init__ 순환 회피).
"""
from __future__ import annotations

import logging
from typing import Any

from sqlalchemy import (
    String, and_, bindparam, case as sql_case, cast, exists, or_, text,
)
from sqlalchemy.orm import Query

from models import Order, ProductionRun
from foms.services.common.partner_order_filter import partner_order_clause
from foms.services.drawing_confirm_cleanup import (
    discount_superseded_drawing_rows,
    load_structured_data_by_order,
)

# 생산 첫 화면이 한 번에 읽는 행 상한(지난 주문 채우기 몫, production_home_read_model). 이름의 KANBAN 은 옛 칸반에서 온 것이다.
PRODUCTION_KANBAN_MAX_ROWS = 300

# 버킷 축 = 단계 + current production run(2026-09-17 CONFIRM→PRODUCTION 재설계).
#   제작대기 = CONFIRM(호환) 또는 PRODUCTION 이면서 current run 없음
#   제작중   = PRODUCTION 이면서 current run 있음
#   제작완료 = CONSTRUCTION
_BUCKET_WAIT_STAGES = ['고객컨펌', 'CONFIRM']
_BUCKET_PROD_STAGES = ['생산', 'PRODUCTION']
_BUCKET_DONE_STAGES = ['시공', 'CONSTRUCTION']
# 생산 대시보드 모집단(숫자판·칸반) 단계. 한글 값(고객컨펌/생산/시공)은 운영에 없으나 sync 가
# 원문 복사라 미래 방어로 유지. 캐시 무효화 범위(dashboard_cache.PRODUCTION_SUMMARY_STAGE_CODES)가
# 이 목록과 같아야 한다 — 계약 테스트가 고정한다.
PRODUCTION_BASE_STAGE_CODES = ('고객컨펌', '생산', '시공', 'CONFIRM', 'PRODUCTION', 'CONSTRUCTION')


def current_production_run_exists() -> Any:
    """``Order`` 에 상관된 EXISTS(current production run) SQL 식.

    ``production_runs`` 부분 유니크 ``uq_production_run_current``(``order_id`` WHERE
    ``is_current``, models.py ProductionRun)를 탐침해 주문당 최대 1행만 본다. JSONB 는
    SQL 에 넣지 않는다(인덱스 보존 — perf-gate 대상 쿼리).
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
    """필터를 적용한 생산 대시보드용 ERP Order 쿼리(정렬 전).

    ``stage_codes`` 는 생산팀 첫 화면(설계서 §12)만 넓혀 쓴다(도면 단계 포함). None 이면 칸반과
    같은 ``PRODUCTION_BASE_STAGE_CODES`` — 기존 호출은 바뀌지 않는다. ``stage_or`` 는 단계와 상관없이 들일 조건
    (생산 첫 화면 AS 줄 — 출고 탭처럼 상태만 본다, 2026-12-22: 단계 칸이 빈 AS 접수 주문이 빠졌다).

    단계 필터는 flat 컬럼 ``Order.erp_stage_code``(index=True)를 직접 참조한다.
    JSONB path cast(``structured_data['workflow']['stage']``, 인덱스 없음)를 제거해
    ``ix_orders_erp_stage_code`` 인덱스 스캔으로 전환한다. erp_stage_code는
    workflow.stage 원문 그대로(JSON 따옴표 없음)이므로 IN 목록은 따옴표를 붙이지 않는다.
    한글 값(고객컨펌/생산/시공)은 운영에 없으나 sync가 원문 복사라 미래 방어로 유지(비용 0).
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
        # lazy import: erp_permissions canonical path (namespace 계약 + circular 회피, 원본 패턴 유지)
        from foms.services.erp_permissions import build_mine_sql_filter, mine_membership_clause
        conds = build_mine_sql_filter(user)
        if conds:
            _q = _q.filter(mine_membership_clause(conds, scope_conds=[_q.whereclause]))
        else:
            _q = _q.filter(Order.id == -1)

    return _q


def _kpi_stage_label_from_erp_stage(stage: str, has_current_run: bool = False) -> str | None:
    """KPI 배지용 버킷 라벨. PRODUCTION 은 current run 유무로 제작대기/제작중을 가른다."""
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
        # ATTACH-LIFE-01: raw SQL 은 ORM 전역 tombstone 필터를 안 받는다 — 삭제된 첨부가
        # 카운트에 남지 않도록 여기서 명시적으로 제외한다(allowlist 대상, 계약 테스트가 고정).
        stmt = text(
            "SELECT order_id, COUNT(*) AS cnt FROM order_attachments "
            "WHERE order_id = ANY(:order_ids) AND deleted_at IS NULL GROUP BY order_id"
        )
        stmt = stmt.bindparams(bindparam('order_ids', value=order_ids))
        rows = db.execute(stmt).fetchall()
        for r in rows:
            att_counts[int(r.order_id)] = int(r.cnt)
        # R3: 교체된 옛 도면 행은 '도면' 탭 목록처럼 세지 않는다(identity map 의 structured_data).
        discount_superseded_drawing_rows(db, att_counts, load_structured_data_by_order(db, order_ids))
    except Exception as e:
        logging.getLogger(__name__).warning("att_counts query failed: %s", e)
    return att_counts


def fetch_production_current_run_ids(db: Any, page_rows: list[Any]) -> set[int]:
    """행 목록 중 current production run 이 있는 주문 id 집합(쿼리 1회, 캐시 없음).

    행 DTO(``build_production_home_enriched_rows``)·묘비 버킷이 PRODUCTION 단계를 제작대기/제작중으로
    가르는 데 쓴다. 빈 목록이면 쿼리 없이 빈 set.
    """
    if not page_rows:
        return set()
    ids = [o.id for o in page_rows]
    rows = (
        db.query(ProductionRun.order_id)
        .filter(ProductionRun.order_id.in_(ids), ProductionRun.is_current.is_(True))
        .all()
    )
    return {int(r.order_id) for r in rows}


def fetch_production_current_run_starts(db: Any, page_rows: list[Any]) -> dict[int, Any]:
    """생산 첫 화면 전용 — current run 이 있는 주문 id → 회차 시작 시각(``started_at``, 없으면 None). 쿼리 1회.

    :func:`fetch_production_current_run_ids` 와 같은 조건 · 같은 색인(``uq_production_run_current``)에 칸 하나만 더 읽는다.
    '내 공정' 탭 판의 재단 '앞 공정'(제작 시작 · 시각)이 쓴다(설계서 2026-11-21-production-my-steps-panel §3-3).
    옛 보드 · 칸반은 id 집합 함수를 그대로 쓴다. 빈 목록이면 쿼리 없이 빈 dict.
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
    """생산 목록 정렬(첫 화면 일거리 줄 순서, ``build_production_home``).

    기본은 시공일 빠른 순(YYYY-MM-DD String(10) 사전순=시간순, index 있음) — 미정(NULL)은 뒤로,
    동률/미정은 created_at 최신 순. 사용자가 실측일/시공일 헤더를 눌렀을 때만 그 컬럼·방향으로
    갈아탄다(ERP 작업 큐와 동일한 sort/dir 규약). 빈 문자열도 미정 취급이라 항상 뒤로 보낸다.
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
