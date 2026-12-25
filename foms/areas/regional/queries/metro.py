"""수도권 주문판의 칸마다 올릴 주문을 읽는다."""

from __future__ import annotations

from collections.abc import Collection

from sqlalchemy import and_, or_
from sqlalchemy.orm import Query, Session

from foms.areas.regional.queries.orders import _fetch_legacy_dashboard_orders
from foms.services.erp_dashboard_search import apply_legacy_dashboard_search_filter
from models import Order

NORMAL_LIMIT = 20
COMPLETED_LIMIT = 50


def load_measured_today_candidates(db: Session, search_query: str) -> list[Order]:
    """실측일이 적힌 실측 단계 주문. 오늘이 실측일인지는 부른 쪽이 가린다."""
    query = _metro(db).filter(
        Order.status.in_(["MEASURED"]),
        Order.measurement_date != None,
        Order.measurement_date != "",
    )
    query = _search(query, search_query).order_by(Order.measurement_date.asc())
    return _fetch_legacy_dashboard_orders(query, label="수도권 긴급 알림")


def load_unscheduled_candidates(db: Session, search_query: str) -> list[Order]:
    """실측일은 있는데 설치일이 빈 실측 단계 주문."""
    query = _metro(db).filter(
        Order.status.in_(["MEASURED"]),
        Order.measurement_date != None,
        Order.measurement_date != "",
        or_(Order.scheduled_date == None, Order.scheduled_date == ""),
    )
    query = _search(query, search_query).order_by(Order.measurement_date.asc())
    return _fetch_legacy_dashboard_orders(query, label="수도권 실측 알림")


def load_before_measurement_candidates(db: Session, search_query: str) -> list[Order]:
    """실측일이 적힌 접수 · 실측 단계 주문과 실측일이 빈 접수 단계 주문."""
    query = _metro(db).filter(
        or_(
            and_(
                Order.status.in_(["RECEIVED", "MEASURED"]),
                Order.measurement_date != None,
                Order.measurement_date != "",
            ),
            and_(
                Order.status == "RECEIVED",
                or_(Order.measurement_date == None, Order.measurement_date == ""),
            ),
        )
    )
    query = _search(query, search_query).order_by(Order.measurement_date.asc())
    return _fetch_legacy_dashboard_orders(query, label="수도권 실측 전 알림")


def load_installation_candidates(db: Session, search_query: str) -> list[Order]:
    """설치일이 적힌 설치 예정 · 상차 예정 주문."""
    query = _metro(db).filter(
        Order.status.in_(["SCHEDULED", "SHIPPED_PENDING"]),
        Order.scheduled_date != None,
        Order.scheduled_date != "",
    )
    query = _search(query, search_query).order_by(Order.scheduled_date.asc())
    return _fetch_legacy_dashboard_orders(query, label="수도권 설치 알림")


def load_as_orders(db: Session, search_query: str) -> list[Order]:
    """AS 를 접수한 주문을 새 주문부터 읽는다."""
    query = _metro(db).filter(Order.status == "AS_RECEIVED")
    query = _search(query, search_query).order_by(Order.created_at.desc())
    return _fetch_legacy_dashboard_orders(query, label="수도권 AS 접수")


def load_hold_orders(db: Session, search_query: str) -> list[Order]:
    """보류한 주문을 새 주문부터 읽는다."""
    query = _metro(db).filter(Order.status == "ON_HOLD")
    query = _search(query, search_query).order_by(Order.created_at.desc())
    return _fetch_legacy_dashboard_orders(query, label="수도권 보류")


def load_normal_orders(db: Session, search_query: str, alert_ids: Collection[int]) -> list[Order]:
    """알림 칸에 오르지 않은 진행 중 주문을 새 주문부터 읽는다."""
    query = _metro(db).filter(
        Order.status.notin_(["COMPLETED", "DELETED", "AS_RECEIVED", "AS_COMPLETED", "ON_HOLD"]),
        ~Order.id.in_(alert_ids),
    )
    return _search(query, search_query).order_by(Order.created_at.desc()).limit(NORMAL_LIMIT).all()


def load_completed_orders(db: Session, search_query: str) -> list[Order]:
    """끝난 주문을 늦게 끝난 것부터 읽는다."""
    query = _metro(db).filter(Order.status.in_(["COMPLETED", "AS_COMPLETED"]))
    return _search(query, search_query).order_by(Order.completion_date.desc()).limit(COMPLETED_LIMIT).all()


def _metro(db: Session) -> Query:
    return db.query(Order).filter(Order.is_regional == False)


def _search(query: Query, search_query: str) -> Query:
    """검색어가 있으면 전화번호와 담당자 이름까지 찾는다."""
    if not search_query:
        return query
    return apply_legacy_dashboard_search_filter(
        query,
        search_query,
        extra_columns=(Order.product, Order.notes),
        include_phone=True,
        include_manager=True,
    )
