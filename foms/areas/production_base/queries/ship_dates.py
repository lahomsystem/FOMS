"""출고일로 주문을 고르는 SQL 조건."""

from __future__ import annotations

import datetime
from typing import Any

from sqlalchemy import and_, func, or_, select

from foms.areas.production_base.schemas.ship_dates import _DIGITS, _MDAYS, _MONTHS
from foms.areas.production_base.schemas.request_dates import all_construction_dates
from models import Order, OrderScheduleDate


def _build_days(sd: Any) -> list[datetime.date]:
    """주문의 시공일 전부."""
    return [datetime.date.fromisoformat(day) for day in all_construction_dates(sd)]


def _build_on(start: str, end: str | None = None) -> Any:
    """일정 표에 ``start`` ~ ``end``(없으면 끝 없음) 사이의 시공일이 있는 주문."""
    on = [OrderScheduleDate.kind == 'construction', OrderScheduleDate.date >= start]
    if end is not None:
        on.append(OrderScheduleDate.date <= end)
    return Order.schedule_dates.any(and_(*on))


def _loading_sql() -> tuple[Any, Any]:
    """(상차 예정일 앞 10자, 그 글이 날짜 꼴인가) — :func:`loading_day` 와 같은 규칙의 SQL.

    ``trim`` · ``substr`` · ``IN`` 만 쓴다. 정규식과 ``GLOB`` 은 SQLite(시험)와 PostgreSQL(운영)에서 다르고,
    ``BETWEEN`` 은 운영 DB 의 글자 정렬 규칙에서 한글 · 기호가 다르게 놓일 수 있다.
    """
    text = func.substr(func.trim(func.coalesce(Order.shipping_scheduled_date, '')), 1, 10)
    shape = and_(*(func.substr(text, i, 1).in_(_DIGITS) for i in (1, 2, 3, 4)),
                 func.substr(text, 5, 1) == '-', func.substr(text, 6, 2).in_(_MONTHS),
                 func.substr(text, 8, 1) == '-', func.substr(text, 9, 2).in_(_MDAYS))
    return text, shape


def _by_loading() -> Any:
    """상차 예정일이 출고일인 지방 주문 — :func:`on_loading` 과 같은 뜻의 SQL.

    날짜 꼴의 상차 예정일이 있고, 시공일이 없거나 상차 예정일이 가장 이른 시공일보다 늦지 않은 주문이다. 결과가 NULL 이 되지 않게 짰다.
    """
    first_build = (select(func.min(OrderScheduleDate.date))
                   .where(OrderScheduleDate.order_id == Order.id, OrderScheduleDate.kind == 'construction')
                   .correlate(Order).scalar_subquery())
    loading, shape = _loading_sql()
    return and_(Order.is_regional.is_(True), shape, or_(first_build.is_(None), loading <= first_build))


def window_condition(start: str, end: str) -> Any:
    """출고일이 ``start`` ~ ``end`` 안일 수 있는 주문을 넉넉히 고른다. 정확한 날은 :func:`ship_dates` 로 다시 센다.

    시공일 없이 희망일만 있는 협력사 주문도 넣는다. 희망일은 JSONB 에 있어 SQL 에서 날짜로 거르지 않는다.
    """
    flat = Order.erp_construction_date
    loading, shape = _loading_sql()
    return or_(
        and_(flat >= start, flat <= end), _build_on(start, end),
        and_(Order.is_regional.is_(True), shape, loading >= start, loading <= end),
        and_(Order.partner_org_id.isnot(None), or_(flat.is_(None), flat == '')),
    )
