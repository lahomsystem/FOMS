"""AS 지도에 올릴 주문을 DB 에서 찾는다."""

from foms.areas.site_map.queries.measure_orders import (
    _apply_map_manager_filter,
    _dialect_name,
    _measurement_search_filter,
)
from foms.persistence.main.models import Order
from foms.services.as_dashboard_helpers import (
    _as_availability_days_expr,
    _as_availability_time_expr,
    erp_as_scope_condition,
)
from foms.services.as_dashboard_read_model import build_as_incomplete_bucket_conditions, build_as_tab_query_conditions

# 카드 배지는 1개만 표기 — 유상 미확정(방문 협의 전 선결 판정)이 최우선,
# 나머지 3키는 미완료 모집단을 상호배타로 3분할하므로 순서 무관하나 방어적으로 명시.
_AS_MAP_BUCKET_PRECEDENCE = ('paid_unconfirmed', 'pending', 'visit_confirmed', 'unassigned')


def _incomplete_conditions(dialect_name):
    """AS 탭과 같은 판정 조건으로 (탭 조건 묶음, 칸별 조건 묶음)을 만든다."""
    conditions = build_as_tab_query_conditions(dialect_name=dialect_name)
    buckets = build_as_incomplete_bucket_conditions(
        incomplete_non_sales_condition=conditions['incomplete_non_sales_condition'],
        as_pending_true=conditions['as_pending_true'],
        as_visit_date_present=conditions['as_visit_date_present'],
        paid_unconfirmed_condition=conditions['paid_unconfirmed_condition'],
    )
    return conditions, buckets


def _filter_availability(query, dialect_name, avail_days, avail_time):
    """방문할 수 있는 요일 · 시간대로 거른다. 아무 때나 된다고 적은 집은 남기고, 안 적은 집은 뺀다."""
    days_key = (avail_days or '').strip().lower()
    if days_key in ('weekday', 'weekend'):
        query = query.filter(
            _as_availability_days_expr(dialect_name=dialect_name).in_((days_key, 'any')))
    elif days_key == 'unknown':
        query = query.filter(_as_availability_days_expr(dialect_name=dialect_name) == '')
    time_key = (avail_time or '').strip().lower()
    if time_key in ('am', 'pm', 'evening'):
        query = query.filter(
            _as_availability_time_expr(dialect_name=dialect_name).in_((time_key, 'any')))
    return query


def build_as_incomplete_map_query(db, q, manager, bucket=None, avail_days=None,
                                  avail_time=None, limit=500):
    """AS 미완료 지도에 올릴 주문을 찾는 쿼리. AS 탭의 미완료 목록과 건수가 같아야 한다.

    날짜로 거르지 않고, 지방 주문은 넣고, 영업이 배달하는 줄은 뺀다.

    Args:
        q: 검색어
        manager: 담당자(일부만 맞아도 된다)
        bucket: 미완료 안의 칸. 모르는 값이면 거르지 않는다
        avail_days: 'weekday' · 'weekend' · 'unknown'(안 적은 집만). 다른 값이면 거르지 않는다
        avail_time: 'am' · 'pm' · 'evening'. 다른 값이면 거르지 않는다
    """
    dialect_name = _dialect_name(db)
    conditions, buckets = _incomplete_conditions(dialect_name)
    query = db.query(Order).filter(Order.active_filter())
    # 주문 상태가 아니라 AS 진행 상태로 고른다. 그래야 탭과 건수가 같다.
    query = query.filter(erp_as_scope_condition())
    query = query.filter(conditions['incomplete_non_sales_condition'])
    query = _measurement_search_filter(query, q)
    query = _apply_map_manager_filter(query, manager)
    bucket_key = (bucket or '').strip()
    if bucket_key in buckets:
        query = query.filter(buckets[bucket_key])
    query = _filter_availability(query, dialect_name, avail_days, avail_time)
    return query.order_by(Order.id.desc()).limit(limit)


def _load_as_bucket_id_sets(db, order_ids):
    """칸마다 어떤 주문이 드는지 {칸: 주문 번호 집합}으로 찾는다. 칸마다 쿼리 한 번이다."""
    if not order_ids:
        return {}
    _, buckets = _incomplete_conditions(_dialect_name(db))
    return {
        key: {row[0] for row in db.query(Order.id).filter(Order.id.in_(order_ids), cond).all()}
        for key, cond in buckets.items()
    }
