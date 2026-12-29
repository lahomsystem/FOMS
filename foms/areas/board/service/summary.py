"""현황판 위쪽 숫자와 첨부 · 담당 표시를 셈한다."""

from __future__ import annotations

import datetime
import logging
from typing import Any, Iterable, Iterator

from sqlalchemy import and_, or_

from foms.areas.board.queries.summary import (
    AlertConditions,
    count_attachments,
    count_orders_by_stage,
    count_orders_on_day,
    read_user_names,
    stage_label,
)
from foms.areas.board.queries.days import _sched_any
from foms.services.common.business_calendar import business_days_until
from foms.services.datetime_kst import now_utc_naive
from foms.services.drawing_confirm_cleanup import discount_superseded_drawing_rows
from foms.services.erp_display import _erp_get_stage, get_today_kst
from foms.services.erp_policy import STAGE_NAME_TO_CODE, STAGE_SQL_FILTER_MAP
from foms.services.integrations.naver_commerce.constants import (
    OWNER_USERNAME,
    SOURCE_MARKER,
)
from foms.services.order_hold.access import enabled as is_order_hold_on
from foms.services.order_hold.listing_queries import add_holds
from models import Order, OrderAssignment, User

logger = logging.getLogger("foms.services.orders.dashboard_read_model")


def _business_alert_date_values(
    today_date: datetime.date,
    *,
    max_business_days: int,
    calendar_window_days: int,
) -> list[str]:
    """오늘부터 정한 영업일 안에 드는 날짜들. 알림을 띄우는 규칙과 같다."""
    values: list[str] = []
    for offset in range(calendar_window_days + 1):
        value = today_date + datetime.timedelta(days=offset)
        days_until = business_days_until(value.isoformat(), today=today_date)
        if days_until is not None and 0 <= days_until <= max_business_days:
            values.append(value.isoformat())
    return values


def compute_orders_summary_slice(stats_query):
    """현황판 위쪽의 알림 수와 단계마다의 주문 수를 센다. 답은 캐시에 그대로 담긴다.

    Args:
        stats_query: 단계와 긴급 조건을 걸기 전의 주문 쿼리. 줄 세우는 조건이 없어야 한다.
    """
    today = get_today_kst()
    rows = count_orders_by_stage(stats_query, _alert_conditions(today))
    today_count = count_orders_on_day(stats_query, today.isoformat())
    by_stage = {row.bucket: row for row in rows}
    summary = {
        'kpis': {
            'urgent_count': sum(row.urgent_cnt for row in rows),
            'measurement_d4_count': sum(row.measurement_d4_cnt for row in rows),
            'construction_d3_count': sum(row.construction_d3_cnt for row in rows),
            'production_d2_count': sum(row.production_d2_cnt for row in rows),
            'drawing_overdue_count': sum(row.overdue_cnt for row in rows),
            'today_count': today_count,
        },
        'process_steps': [_process_step(label, by_stage.get(label)) for label in STAGE_SQL_FILTER_MAP],
    }
    return add_holds(summary, stats_query, stage_label(), late_conditions(today)) if is_order_hold_on() else summary


def _process_step(label: str, row: Any) -> dict[str, Any]:
    if row is None:
        return {'label': label, 'count': 0, 'overdue': 0, 'imminent': 0}
    return {'label': label, 'count': row.cnt, 'overdue': row.overdue_cnt, 'imminent': row.imminent_cnt}


def late_conditions(today: datetime.date) -> dict[str, Any]:
    """늦음 경보의 이름마다 그 경보가 붙는 주문의 조건."""
    alerts = _alert_conditions(today)._asdict()
    del alerts['imminent']
    return alerts


def _alert_conditions(today: datetime.date) -> AlertConditions:
    """알림마다 어떤 주문을 셀지 정한다. 목록의 줄에 붙는 알림과 같은 주문이 세어져야 한다."""
    measurement_dates = _business_alert_date_values(today, max_business_days=4, calendar_window_days=12)
    construction_dates = _business_alert_date_values(today, max_business_days=3, calendar_window_days=10)
    production_dates = _business_alert_date_values(today, max_business_days=2, calendar_window_days=10)
    measurement_d4 = Order.erp_measurement_date.in_(measurement_dates)
    # 시공일이 여러 날인 주문도 빠지지 않게 일정 표에서 찾는다.
    construction_d3 = _sched_any('construction', construction_dates)
    production_d2 = and_(
        _sched_any('construction', production_dates),
        or_(Order.erp_stage_code.is_(None), Order.erp_stage_code != 'CONSTRUCTION'),
    )
    return AlertConditions(
        measurement_d4=measurement_d4,
        construction_d3=construction_d3,
        production_d2=production_d2,
        imminent=or_(measurement_d4, construction_d3, production_d2),
        drawing_overdue=and_(
            Order.erp_stage_code.in_(['DRAWING', 'CONFIRM']),
            Order.erp_stage_updated_at.isnot(None),
            Order.erp_stage_updated_at <= now_utc_naive() - datetime.timedelta(hours=48),
        ),
    )


def compute_orders_attachment_assignee_maps(db, page_orders, page_sds):
    """한 쪽에 보이는 주문의 첨부 수와 담당 직원 이름을 모은다.

    답은 JSON 으로 캐시에 담긴다. JSON 의 열쇠는 글자뿐이라 번호를 글자로 바꿔 돌려준다.

    Args:
        db: 이 요청이 쓰는 DB 세션.
        page_orders: 지금 쪽에 보일 주문.
        page_sds: 주문 번호 -> 주문 문서.
    """
    att_counts = _attachment_counts(db, page_orders, page_sds) if page_orders else {}
    assignee_ids: set[int] = set()
    for o in page_orders:
        assignee_ids.update(_whole_numbers(_stage_assignees(o, page_sds[o.id])))
    names = read_user_names(db, assignee_ids) if assignee_ids else {}
    return {
        'att_counts': {str(order_id): count for order_id, count in att_counts.items()},
        'user_map': {str(user_id): name for user_id, name in names.items()},
    }


def _attachment_counts(db, page_orders, page_sds) -> dict[int, int]:
    """주문마다 첨부 수를 센다. 새것으로 바뀐 옛 도면은 첨부 목록에 나오지 않으므로 뺀다."""
    try:
        counts = count_attachments(db, [o.id for o in page_orders])
        return discount_superseded_drawing_rows(db, counts, {o.id: page_sds.get(o.id) for o in page_orders})
    except Exception as error:  # noqa: BLE001 — 첨부 수를 세지 못해도 주문 목록은 보여야 한다.
        logger.warning("att_counts query failed: %s", error)
        return {}


def _stage_assignees(o, sd) -> Iterable[Any]:
    """지금 단계를 맡은 직원 번호. 문서에 적힌 그대로라 숫자가 아닌 값도 섞여 있다."""
    stage = _erp_get_stage(o, sd)
    stage_code = STAGE_NAME_TO_CODE.get(stage, stage)
    assignments = sd.get('assignments') or {}
    if stage_code in ('MEASURE', 'CONFIRM'):
        return assignments.get('sales_assignee_user_ids') or []
    if stage_code == 'DRAWING':
        return assignments.get('drawing_assignee_user_ids') or _listed_drawing_assignees(assignments, sd)
    return []


def _listed_drawing_assignees(assignments: dict, sd: dict) -> list[Any]:
    """번호만 모아 둔 칸이 빈 주문은 도면 담당자 명단에서 번호를 찾는다. 명단은 두 자리에 적혀 있을 수 있다."""
    listed = (assignments.get('drawing_assignees') or []) + (sd.get('drawing_assignees') or [])
    return [person['id'] for person in listed if isinstance(person, dict) and person.get('id')]


def _whole_numbers(values: Iterable[Any]) -> Iterator[int]:
    for value in values:
        try:
            yield int(value)
        except (TypeError, ValueError):
            continue


def compute_unassigned_intake_order_ids(db, page_orders, page_sds) -> set[int]:
    """현재 페이지에서 아직 담당이 정해지지 않은 주문 번호.

    외부 채널 수집 주문(``structured_data['source']``)은 영업사원 대신 보류함 계정이
    담당으로 달려 들어온다. 대시보드 '담당' 칸에 그 계정 이름이 그대로 뜨면 사람이 배정된
    것처럼 보이므로, 여기서 뽑은 주문에는 '담당 미지정'을 대신 띄운다.

    담당은 주문 문서가 아니라 배정 표(``OrderAssignment``, 지금 맡은 영업)에서 본다.
    담당을 정하면 바로 사라져야 하므로 기억해 두지 않고 요청마다 센다.
    바깥에서 들어온 주문이 한 건도 없는 쪽에서는 DB 를 읽지 않는다.

    Args:
        db: 지금 요청의 DB 세션.
        page_orders: 지금 쪽에 보이는 주문.
        page_sds: 주문 번호 → 주문 문서.

    Returns:
        보류함이 담당인 주문 번호. 보류함 계정이 없으면 비어 있다.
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
