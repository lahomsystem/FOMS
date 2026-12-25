"""실측 지도에 올릴 주문을 DB 에서 찾는다."""

import logging

from sqlalchemy import String, and_, cast, func, or_

from foms.persistence.main.models import Order, OrderScheduleDate
from foms.services.measurement_read_model import apply_measurement_dashboard_order_scope

logger = logging.getLogger(__name__)


def _dialect_name(db):
    """붙어 있는 DB 의 종류. 알 수 없으면 빈 글."""
    try:
        bind = db.get_bind()
        return getattr(getattr(bind, 'dialect', None), 'name', '') or ''
    except Exception:  # noqa: BLE001 — 종류를 못 읽어도 어느 DB 에서나 도는 식으로 찾으면 된다
        logger.warning("DB 종류를 읽지 못했다", exc_info=True)
        return ''


def _measurement_date_variants(yyyy_mm_dd):
    """
    일정 날짜는 여러 모양으로 저장돼 있어, 같은 날을 뜻하는 모양을 모두 돌려준다.
    하이픈 · 점 · 슬래시로 나눈 것과, 월 · 일 앞의 0 을 뺀 것까지 여섯 가지다.
    """
    if not yyyy_mm_dd or len(yyyy_mm_dd) < 10:
        return [yyyy_mm_dd] if yyyy_mm_dd else []
    parts = yyyy_mm_dd.replace('.', '-').replace('/', '-').split('-')
    if len(parts) != 3:
        return [yyyy_mm_dd]
    y, m, d = parts[0], parts[1].lstrip('0') or '0', parts[2].lstrip('0') or '0'
    m2, d2 = parts[1], parts[2]  # zero-padded
    variants = [
        f"{y}-{m2}-{d2}", 
        f"{y}-{m}-{d}",
        f"{y}.{m2}.{d2}",
        f"{y}.{m}.{d}",
        f"{y}/{m2}/{d2}",
        f"{y}/{m}/{d}",
    ]
    return list(dict.fromkeys(variants))


def _measurement_search_filter(query, q):
    """고객·담당자·주소·주문ID 전체 검색 (Order + ERP Beta structured_data)."""
    if not q or not q.strip():
        return query
    term = f'%{q.strip()}%'
    return query.filter(
        or_(
            cast(Order.id, String).ilike(term),  # perf-ok: bounded id search admin/cold path
            Order.customer_name.ilike(term),  # perf-ok: ix_orders_customer_name_trgm
            Order.manager_name.ilike(term),  # perf-ok: ix_orders_manager_name_trgm
            Order.address.ilike(term),  # perf-ok: ix_orders_address_trgm
            and_(
                Order.is_erp_order == True,
                cast(Order.structured_data, String).ilike(term)  # perf-ok: ix_orders_structured_data_text_trgm
            )
        )
    )


def _measurement_date_prefix_expr(db, date_column):
    """Return the first 8 normalized digits from a schedule-date column.

    PostgreSQL keeps the legacy `regexp_replace` path. SQLite falls back to nested
    `replace()` calls so local dev/test QA can execute the same query family.
    """
    trimmed = func.trim(date_column)
    if _dialect_name(db) == "postgresql":
        normalized = func.regexp_replace(trimmed, r"[^0-9]", "", "g")
        return func.substring(normalized, 1, 8)

    normalized = trimmed
    for token in ("-", ".", "/", " "):
        normalized = func.replace(normalized, token, "")
    return func.substr(normalized, 1, 8)


def _apply_map_manager_filter(query, manager):
    """담당자 부분 일치 필터 (Order.manager_name + ERP structured_data)."""
    if not (manager and manager.strip()):
        return query
    manager_term = f'%{manager.strip()}%'
    return query.filter(
        or_(
            Order.manager_name.ilike(manager_term),  # perf-ok: ix_orders_manager_name_trgm
            and_(
                Order.is_erp_order == True,
                cast(Order.structured_data, String).ilike(manager_term)  # perf-ok: ix_orders_structured_data_text_trgm
            )
        )
    )


def _on_measurement_day(db, query, date):
    """그날 실측할 주문만 남긴다. 날짜 모양이 달라도 숫자만 뽑아 견줘 찾는다."""
    query = query.join(OrderScheduleDate, Order.id == OrderScheduleDate.order_id)
    normalized_date_prefix = _measurement_date_prefix_expr(db, OrderScheduleDate.date)
    query = query.filter(
        OrderScheduleDate.kind == 'measurement',
        or_(
            OrderScheduleDate.date.in_(_measurement_date_variants(date)),
            normalized_date_prefix == date.replace('-', '')[:8]
        )
    )
    return query.distinct()


def build_measurement_map_query(db, date, q, manager, dashboard, limit=500):
    """
    실측 지도/대시보드 공통 주문 검색 쿼리.
    measurement 지도/동선이 사용하던 legacy query 규칙을 유지한다.
    화면 본문의 recent-only `dashboard_active_filter(days=60)`는 여기 적용하지 않는다.

    Args:
        db: DB 세션
        date: 실측일 (YYYY-MM-DD)
        q: 검색어
        manager: 담당자 필터 (부분 일치)
        dashboard: 'measurement' 등
        limit: 최대 주문 수

    Returns:
        SQLAlchemy query (아직 .all() 호출 전)
    """

    query = db.query(Order).filter(Order.active_filter())
    query = _measurement_search_filter(query, q)

    # 자가실측 상태는 플래그 있는 주문만 포함. 지방주문(is_regional)도 실측 대시보드에 표시.
    if dashboard == 'measurement':
        query = apply_measurement_dashboard_order_scope(query)
    else:
        query = query.filter(
            Order.is_regional != True,
            ~Order.status.in_(['SELF_MEASUREMENT', 'SELF_MEASURED'])
        )

    query = _apply_map_manager_filter(query, manager)

    if date:
        query = _on_measurement_day(db, query, date)

    query = query.order_by(Order.id.desc()).limit(limit)

    return query
