"""ship_dates.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

import datetime
from typing import Any

from sqlalchemy import and_, func, or_, select

from foms.areas.production_base.schemas.ship_dates import _DIGITS, _MDAYS, _MONTHS
from foms.services.orders.construction_dates import all_construction_dates
from models import Order, OrderScheduleDate


def _build_days(sd: Any) -> list[datetime.date]:
    """시공일 전부(:func:`all_construction_dates` 를 날로) — 한 줄에서 한 번만 읽게 :func:`ship_fields` 가 같이 쓴다."""
    return [datetime.date.fromisoformat(day) for day in all_construction_dates(sd)]


def _build_on(start: str, end: str | None = None) -> Any:
    """일정 표(출고 화면과 같은 표)에 ``start`` ~ ``end``(없으면 끝 없음) 시공일 줄이 있는 주문(EXISTS — 쿼리 수는 그대로)."""
    on = [OrderScheduleDate.kind == 'construction', OrderScheduleDate.date >= start]
    if end is not None:
        on.append(OrderScheduleDate.date <= end)
    return Order.schedule_dates.any(and_(*on))


def _loading_sql() -> tuple[Any, Any]:
    """(상차 예정일 앞 10자 글, 그 글이 날짜 꼴인가) — :func:`loading_day` 와 같은 꼴 규칙의 SQL.

    SQLite(시험) · PostgreSQL(운영)에서 같은 뜻이 되게 ``trim`` · ``substr`` · 같음(``IN``)만 쓴다 — 정규식 · ``GLOB`` 은 DB 마다
    다르고, 글자 크기 견주기(``BETWEEN``)는 운영 PostgreSQL 정렬 규칙(en_US)에서 한글 · 기호가 다르게 놓일 수 있다.
    """
    text = func.substr(func.trim(func.coalesce(Order.shipping_scheduled_date, '')), 1, 10)
    shape = and_(*(func.substr(text, i, 1).in_(_DIGITS) for i in (1, 2, 3, 4)),
                 func.substr(text, 5, 1) == '-', func.substr(text, 6, 2).in_(_MONTHS),
                 func.substr(text, 8, 1) == '-', func.substr(text, 9, 2).in_(_MDAYS))
    return text, shape


def _by_loading() -> Any:
    """SQL 로 본 ① 갈래(:func:`on_loading` 과 같은 뜻) — 날짜 꼴 상차 예정일이 적힌 지방 주문이고 시공일(일정 표)이 없거나 상차
    예정일이 가장 이른 시공일과 같거나 앞. NULL 이 되지 않게 짰다(``IS TRUE`` · 서브쿼리 NULL 은 ``IS NULL`` 갈래가 받는다).
    """
    first_build = (select(func.min(OrderScheduleDate.date))
                   .where(OrderScheduleDate.order_id == Order.id, OrderScheduleDate.kind == 'construction')
                   .correlate(Order).scalar_subquery())
    loading, shape = _loading_sql()
    return and_(Order.is_regional.is_(True), shape, or_(first_build.is_(None), loading <= first_build))


def window_condition(start: str, end: str) -> Any:
    """출고일이 ``start`` ~ ``end`` 안일 수 있는 주문(넉넉한 후보 — 정확한 날은 파이썬이 :func:`ship_dates` 로 다시 센다).

    도면 마감 자동 알림(``notifications/drawing_deadline_plan.due_alerts``)이 화면과 같은 출처로 후보를 고른다: 납작 열 ·
    일정 표 시공일 · 지방 상차 예정일 · 시공일 없이 희망일만 있을 수 있는 협력사 주문(희망일은 JSONB 라 SQL 에서 고르지 않는다).
    """
    flat = Order.erp_construction_date
    loading, shape = _loading_sql()
    return or_(
        and_(flat >= start, flat <= end), _build_on(start, end),
        and_(Order.is_regional.is_(True), shape, loading >= start, loading <= end),
        and_(Order.partner_org_id.isnot(None), or_(flat.is_(None), flat == '')),
    )
