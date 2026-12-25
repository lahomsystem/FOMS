"""주문판에 올릴 주문을 정해 둔 수까지만 읽고, 넘치면 기록에 남긴다."""

import logging

from sqlalchemy.orm import Query, Session

from foms.services.erp_dashboard_search import LEGACY_DASHBOARD_ORDER_LIMIT, apply_legacy_dashboard_search_filter
from models import Order

logger = logging.getLogger(__name__)


def _fetch_legacy_dashboard_orders(query, *, label: str, cap: int = LEGACY_DASHBOARD_ORDER_LIMIT) -> list:
    """주문을 상한까지만 읽고, 상한을 넘으면 로그에 남긴다.

    이 주문판들은 읽어 온 주문을 파이썬에서 상태와 날짜로 나눈다. 상한에 걸려 빠진 주문이
    있으면 어떤 칸은 통째로 빌 수 있어, 모르고 지나치지 않게 남긴다.

    상한보다 한 건 더 읽어 넘쳤는지 알아내므로 건수를 따로 세지 않는다.

    Args:
        query: 정렬까지 끝난 ``Order`` 쿼리.
        label: 로그에 남길 화면 이름.
        cap: 화면에 올릴 주문 수의 상한.

    Returns:
        최대 ``cap`` 개의 ``Order``.
    """
    rows = query.limit(cap + 1).all()
    if len(rows) > cap:
        logger.warning(
            "[legacy-dashboard] %s 캡 발동: 모집단 > %s건 — 초과분이 화면에서 누락된다",
            label, cap,
        )
        return rows[:cap]
    return rows


def load_regional_orders(db: Session, search_query: str) -> list[Order]:
    """지방 주문판에 올릴 주문을 새 주문부터 읽는다."""
    query = db.query(Order).filter(Order.is_regional == True, Order.active_filter())
    query = _search(query, search_query, (Order.product, Order.regional_memo, Order.notes))
    return _fetch_legacy_dashboard_orders(query.order_by(Order.id.desc()), label="지방 대시보드")


def load_self_measurement_orders(db: Session, search_query: str) -> list[Order]:
    """자가실측 주문판에 올릴 주문을 새 주문부터 읽는다."""
    query = db.query(Order).filter(Order.is_self_measurement == True, Order.active_filter())
    query = _search(query, search_query, (Order.product, Order.notes))
    return _fetch_legacy_dashboard_orders(query.order_by(Order.id.desc()), label="자가실측 대시보드")


def _search(query: Query, search_query: str, extra_columns: tuple) -> Query:
    """검색어가 있으면 전화번호까지 찾되 담당자 이름은 찾지 않는다."""
    if not search_query:
        return query
    return apply_legacy_dashboard_search_filter(
        query, search_query, extra_columns=extra_columns, include_phone=True, include_manager=False
    )
