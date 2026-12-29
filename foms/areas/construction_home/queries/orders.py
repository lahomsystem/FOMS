"""시공 화면 목록에 올릴 주문을 DB 에서 거르고 세고 줄 세운다."""

from __future__ import annotations

import datetime
import logging
from typing import Any, Sequence

from sqlalchemy import and_, bindparam, case as sql_case, or_, text
from sqlalchemy.orm import Query

from foms.areas.construction_home.schemas.stages import (
    CONSTRUCTION_ACTIVE_STAGE_CODES,
    CONSTRUCTION_ALL_STAGE_CODES,
    CONSTRUCTION_DASHBOARD_PAGE_SIZE,
    CONSTRUCTION_DONE_STAGE_CODES,
    PC_WAIT_STAGE_CODES,
    capped_list_total,
)
from foms.core.order_doc import read_doc
from foms.services.drawing_confirm_cleanup import discount_superseded_drawing_rows, load_structured_data_by_order
from foms.services.erp_dashboard_search import erp_order_dashboard_search_predicate, search_query_tokens
from foms.services.erp_display import _erp_alerts, self_measurement_four_checks_done
from foms.services.order_hold.listing import settle_alerts
from foms.services.orders.board_state_display import construction_display_stage
from foms.services.orders.item_construction_view import visit_open
from foms.services.partners.schedule_request import partner_request_after
from models import Order, OrderScheduleDate


def apply_construction_stage_sql_filter(query: Query, f_stage: str) -> Query:
    """고른 단계의 주문만 남긴다. 모르는 단계면 거르지 않는다.

    문서 안의 단계가 아니라 ``Order.erp_stage_code`` 칸을 본다. 두 값은 늘 같고, 이 칸에는 색인이 있다.
    """
    if not f_stage:
        return query
    if f_stage in ("시공대기", "시공중"):
        return query.filter(Order.erp_stage_code.in_(CONSTRUCTION_ACTIVE_STAGE_CODES))
    if f_stage == "시공완료":
        return query.filter(Order.erp_stage_code.in_(CONSTRUCTION_DONE_STAGE_CODES))
    return query


def apply_construction_list_scope_filter(query: Query, f_stage: str, extra_ids: Sequence[int] = ()) -> Query:
    """시공 화면에 드는 단계의 주문만 남긴다. 쪽을 나누기 전에 건다.

    줄을 만들 때도 단계를 거르지만, 그때는 이미 읽은 쪽 안에서만 고른다. 여기서 먼저 거르지 않으면
    새로 접수한 다른 단계 주문이 첫 쪽을 채워 시공할 집이 하나도 안 보인다. 끝난 집도 사진을 다시 올리고
    AS 를 접수해야 하므로 함께 든다.

    Args:
        query: 다른 조건을 이미 건 주문 쿼리.
        f_stage: 고른 단계('' 또는 시공대기 · 시공중 · 시공완료). 비면 시공 단계 모두다.
        extra_ids: 단계를 안 골랐을 때와 시공대기 · 시공중일 때 더할 주문 번호. 나눠 시공하는 생산 단계 집이라
            시공완료에는 넣지 않는다.
    """
    if f_stage in ("시공대기", "시공중"):
        stage_clause = Order.erp_stage_code.in_(CONSTRUCTION_ACTIVE_STAGE_CODES)
    elif f_stage:
        return apply_construction_stage_sql_filter(query, f_stage)
    else:
        stage_clause = Order.erp_stage_code.in_(CONSTRUCTION_ALL_STAGE_CODES)
    if extra_ids:
        return query.filter(or_(stage_clause, Order.id.in_(list(extra_ids))))
    return query.filter(stage_clause)


def compute_construction_kpis_and_badges(
    query: Query, split_ids: Sequence[int] = ()
) -> tuple[dict[str, dict[str, int]], dict[str, int]]:
    """단계마다 몇 집인지와 위쪽 숫자(긴급 · 시공 D-3)를 센다. 문서에서 필요한 칸만 읽는다.

    ``split_ids``(나눠 시공하는 생산 단계 주문)는 목록 줄과 같이 방문이 열렸으면 시공중, 아니면 시공대기로 센다.
    """
    split = set(split_ids or ())
    sd_json = Order.structured_data
    kpi_rows = query.order_by(None).with_entities(
        Order.id,
        sd_json["flags"].label("sd_flags"),
        sd_json["schedule"].label("sd_schedule"),
        sd_json["workflow"].label("sd_workflow"),
        Order.is_self_measurement,
        Order.status,
    ).all()
    step_stats = {
        stage: {"count": 0, "overdue": 0, "imminent": 0} for stage in ("시공대기", "시공중", "시공완료")
    }
    kpis = {
        "urgent_count": 0,
        "construction_d3_count": 0,
        "measurement_d4_count": 0,
        "production_d2_count": 0,
    }
    for row in kpi_rows:
        if row.is_self_measurement and not self_measurement_four_checks_done(row):
            continue
        structured_data = {
            "flags": read_doc(row.sd_flags),
            "schedule": read_doc(row.sd_schedule),
            "workflow": read_doc(row.sd_workflow),
        }
        display_stage = construction_display_stage(row, structured_data)
        if not display_stage and row.id in split:
            display_stage = "시공중" if visit_open(structured_data) else "시공대기"
        if not display_stage:
            continue
        alerts = settle_alerts(_erp_alerts(row, structured_data, 0), structured_data, row.status)
        if display_stage in step_stats:
            step_stats[display_stage]["count"] += 1
            if alerts.get("construction_d3"):
                step_stats[display_stage]["imminent"] += 1
        if alerts.get("urgent"):
            kpis["urgent_count"] += 1
        if alerts.get("construction_d3"):
            kpis["construction_d3_count"] += 1
    return step_stats, kpis


def fetch_construction_attachment_counts(db: Any, orders: list[Any]) -> dict[int, int]:
    """주문마다 첨부가 몇 장인지 한 번에 센다."""
    att_counts: dict[int, int] = {}
    if not orders:
        return att_counts
    try:
        order_ids = [order.id for order in orders]
        # 글자로 쓴 SQL 에는 삭제한 첨부를 빼 주는 공통 조건이 걸리지 않는다. 그래서 여기서 직접 뺀다.
        stmt = text(
            "SELECT order_id, COUNT(*) AS cnt FROM order_attachments "
            "WHERE order_id = ANY(:order_ids) AND deleted_at IS NULL GROUP BY order_id"
        )
        stmt = stmt.bindparams(bindparam("order_ids", value=order_ids))
        rows = db.execute(stmt).fetchall()
        for row in rows:
            att_counts[int(row.order_id)] = int(row.cnt)
        # 새 도면으로 바뀐 옛 도면은 '도면' 탭과 똑같이 세지 않는다.
        discount_superseded_drawing_rows(db, att_counts, load_structured_data_by_order(db, order_ids))
    except Exception as exc:  # noqa: BLE001 — 첨부 수를 못 세도 목록은 떠야 한다. 센 데까지만 보인다.
        logging.getLogger(__name__).warning("att_counts query failed: %s", exc)
    return att_counts


def construction_list_order_clauses(sort: str = '', sort_dir: str = 'asc') -> list[Any]:
    """목록을 줄 세우는 차례를 만든다.

    Args:
        sort: 머리 칸에서 고른 정렬(``measure_date`` · ``construction_date``). 비면 접수 최신순.
        sort_dir: ``asc`` · ``desc``. 날짜 정렬일 때만 쓴다.

    Returns:
        `order_by` 에 펼쳐 넣을 것. 날짜 정렬이면 방향과 상관없이 날짜가 빈 집이 맨 뒤다.
    """
    column = {
        'measure_date': Order.erp_measurement_date,
        'construction_date': Order.erp_construction_date,
    }.get(sort)
    if column is None:
        return [Order.created_at.desc()]
    blank_last = sql_case((column.is_(None), 1), ((column == ''), 1), else_=0)
    direction = column.desc() if sort_dir == 'desc' else column.asc()
    return [blank_last.asc(), direction, Order.created_at.desc()]


def paginate_construction_orders(
    list_query: Query,
    *,
    page: int,
    per_page: int = CONSTRUCTION_DASHBOARD_PAGE_SIZE,
    total_cap: int,
    sort: str = '',
    sort_dir: str = 'asc',
) -> tuple[int, int, int, list[Any]]:
    """한 쪽을 읽어 (쪽, 모두 몇 쪽, 모두 몇 집, 주문들)을 준다. 집 수는 ``total_cap`` 까지만 센다."""
    if page < 1:
        page = 1
    total_orders = capped_list_total(list_query, cap=total_cap)
    total_pages = max(1, (total_orders + per_page - 1) // per_page) if total_orders else 0
    if total_pages and page > total_pages:
        page = total_pages
    offset = (page - 1) * per_page
    page_rows = (
        list_query.order_by(*construction_list_order_clauses(sort, sort_dir))
        .offset(offset)
        .limit(per_page)
        .all()
    )
    return page, total_pages, total_orders, page_rows


def apply_construction_search_filter(list_query: Query, f_q: str) -> Query:
    """검색어의 낱말이 모두 들어 있는 주문만 남긴다. 낱말의 차례는 상관없다.

    낱말을 나누는 규칙은 통합 검색과 같다. 띄어 친 전화번호는 한 낱말이고 ``#5335`` 는 5335 다.
    """
    tokens = search_query_tokens(f_q)
    if not tokens:
        return list_query
    return list_query.filter(
        and_(*[erp_order_dashboard_search_predicate(f"%{tok}%", raw_query=tok) for tok in tokens])
    )


def scheduled_wait_ids(query: Any, today: datetime.date) -> list[int]:
    """오늘 이후 시공일이 잡혔거나 오늘 이후 협력사 희망일이 있는 생산 전 · 생산 단계 주문 번호(``query`` 범위 안, 쿼리 1번)."""
    today_iso = today.isoformat()
    yesterday_iso = (today - datetime.timedelta(days=1)).isoformat()
    rows = (
        query.order_by(None)
        .filter(
            Order.erp_stage_code.in_(PC_WAIT_STAGE_CODES),
            or_(
                Order.schedule_dates.any(and_(OrderScheduleDate.kind == "construction",
                                              OrderScheduleDate.date >= today_iso)),
                partner_request_after(yesterday_iso),
            ),
        )
        .with_entities(Order.id)
        .all()
    )
    return sorted({int(r[0]) for r in rows})
