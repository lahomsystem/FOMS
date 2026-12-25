"""실측 현황에 올릴 주문의 범위와 날짜 조건을 만든다."""

from __future__ import annotations

from sqlalchemy import and_, or_
from sqlalchemy.orm import selectinload

from foms.services.erp_display import _ensure_dict
from foms.services.erp_permissions import build_mine_sql_filter, mine_membership_clause
from models import Order, OrderScheduleDate


def measurement_dashboard_order_clause() -> object:
    """:func:`apply_measurement_dashboard_order_scope` 의 조건만 — 주문을 고르는 다른 조회가 칸 하나로 함께 물을 때 쓴다."""
    return or_(
        and_(
            Order.is_regional != True,
            ~Order.status.in_(['SELF_MEASUREMENT', 'SELF_MEASURED']),
        ),
        Order.is_self_measurement == True,
        Order.is_regional == True,
    )


def apply_measurement_dashboard_order_scope(query):
    """실측 대시보드·지도·summary API 공통 주문 범위 필터.

    자가실측 상태(SELF_MEASUREMENT/SELF_MEASURED)는 is_self_measurement 또는
    is_regional 플래그가 있는 주문만 포함한다. 지방주문(is_regional)도 실측 대시보드에 표시.
    """
    return query.filter(measurement_dashboard_order_clause())


def measurement_schedule_on_dates(dates) -> object:
    """실측 일정이 ``dates`` 가운데 하루라도 걸리는 주문을 찾는 조건.

    날짜는 일정을 하루에 한 줄씩 펼쳐 둔 ``order_schedule_dates`` 에서 찾는다. 주문의
    ``measurement_date`` 컬럼에는 날짜가 여럿이어도 첫 날짜만 들어 있다. 이 표는 주문을 저장할
    때마다 `order_date_sync` 가 맞추고, ``(date, order_id) WHERE kind='measurement'`` 인덱스가
    있어 빨리 찾는다. `foms.services.orders.dashboard_control_tower._sched_any` 도 같은 조건을 쓴다.

    ``date`` 컬럼은 글자라서 '미정' 같은 값이 섞여 있다. 앞뒤로 견주면 이런 값까지 걸릴 수 있어
    날짜가 **똑같은 것만** 찾는다.

    Args:
        dates: 'YYYY-MM-DD' 문자열 목록.

    Returns:
        SQLAlchemy EXISTS 조건.
    """
    return Order.schedule_dates.any(
        and_(
            OrderScheduleDate.kind == "measurement",
            OrderScheduleDate.date.in_(list(dates)),
        )
    )


# 메인 목록에 보일 상한과 DB 에서 처음 읽어 올 상한. 둘은 늘 같아야 한다. 덜 읽으면 보여야 할
# 주문이 빠지고, 더 읽으면 읽어 놓고 버린다.
MEASUREMENT_MAIN_DISPLAY_CAP = 300
MEASUREMENT_MAIN_SEED_LIMIT = MEASUREMENT_MAIN_DISPLAY_CAP


def fetch_measurement_main_seed_rows(list_query) -> list:
    """메인 목록에 올릴 주문을 새 주문부터 표시 상한만큼 읽는다."""
    rows = (
        list_query.options(selectinload(Order.schedule_dates))
        .order_by(Order.id.desc())
        .limit(MEASUREMENT_MAIN_SEED_LIMIT)
        .all()
    )
    for row in rows:
        row.structured_data = _ensure_dict(row.structured_data)  # type: ignore[assignment]
    return rows


def _build_measurement_raw_match_filter(date_values):
    """일정표(order_schedule_dates) 밖에서 실측일을 찾는 보충 술어 — 평평한 컬럼만 본다.

    주문 문서(structured_data)를 글자로 바꿔 뒤지지 않는다. 행마다 큰 JSON 을 풀어 읽느라 느리고,
    걸리는 것도 대개 만든 시각 같은 기록이다. 일정표에 빠진 주문도 평평한 컬럼에는 날짜가 있다.
    """
    values = [str(v).strip() for v in date_values if str(v or '').strip()]
    if not values:
        return None

    conditions = []
    for value in values:
        conditions.append(Order.measurement_date.ilike(f'%{value}%'))  # perf-ok: 일정표에 빠진 주문을 찾을 때만 쓰고 읽는 건수에 상한이 있다
        conditions.append(Order.erp_measurement_date == value)
    return or_(*conditions) if conditions else None


def only_mine(query, current_user, mine_filter_active):
    """'내 것만'이 켜져 있으면 내가 맡은 주문만 남긴다."""
    if not mine_filter_active:
        return query
    # 조건을 OR 로 묶지 않고 갈래별 주문 번호 UNION 으로 묻는다(trgm 인덱스를 탄다).
    mine_clause = mine_membership_clause(build_mine_sql_filter(current_user))
    return query if mine_clause is None else query.filter(mine_clause)


#: 일정표에 빠진 주문을 찾을 때 한 번에 읽는 상한.
RAW_MATCH_LIMIT = 1500


def orders_missing_from_schedule(base_query, date_values, current_user, mine_filter_active, *options) -> list:
    """일정표에는 없지만 평평한 컬럼에 ``date_values`` 가운데 하루가 적힌 주문. 날짜는 부르는 쪽이 다시 확인한다."""
    raw_match = _build_measurement_raw_match_filter(date_values)
    if raw_match is None:
        return []
    query = only_mine(base_query.filter(raw_match), current_user, mine_filter_active)
    orders = (
        query.options(*options, selectinload(Order.schedule_dates))
        .order_by(Order.id.desc())
        .limit(RAW_MATCH_LIMIT)
        .all()
    )
    for order in orders:
        order.structured_data = _ensure_dict(order.structured_data)  # type: ignore[assignment]
    return orders
