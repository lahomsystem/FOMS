"""주문이 그날 실측 · 시공인지 가리는 SQL 조건."""

from __future__ import annotations

from sqlalchemy import and_, or_

from foms.areas.board.queries.tower import _SELF_MEASURE_DONE_SQL
from foms.services.partners.schedule_request import partner_request_on
from models import Order, OrderScheduleDate


def _sched_any(kind: str, dates: list[str]):
    """order_schedule_dates(kind)가 dates 중 하나에 걸리는 주문 EXISTS 술어.

    Args:
        kind: 일정 종류('measurement'|'construction' 등).
        dates: 'YYYY-MM-DD' 문자열 목록.

    Returns:
        SQLAlchemy EXISTS 술어(복수 일정 주문도 각 날짜에 모두 걸린다).
    """
    return Order.schedule_dates.any(
        and_(OrderScheduleDate.kind == kind, OrderScheduleDate.date.in_(list(dates)))
    )


def _construction_on(dates: list[str]):
    """시공 술어: 우리 시공일 + 확정 대기 협력사 희망 시공일(시공은 우리가 한다)."""
    return or_(_sched_any('construction', dates), partner_request_on(dates))


def _measure_on(dates: list[str]):
    """실측일 술어: 복수 일정 포함 + 자가실측 4체크 완료 주문 제외.

    Args:
        dates: 'YYYY-MM-DD' 문자열 목록.

    Returns:
        SQLAlchemy 술어(실측 대시보드 패널 카운트와 동일 모집단).
    """
    return and_(_sched_any('measurement', dates), ~_SELF_MEASURE_DONE_SQL)
