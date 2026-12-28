"""주문 한 건의 시공일과 AS 방문일을 DB 에서 읽는다."""

from __future__ import annotations

from typing import Any

from sqlalchemy import select

from models import OrderScheduleDate


def fetch_order_days(db: Any, order_id: int) -> list[Any]:
    """그 주문의 시공일 · AS 방문일 줄 ``(종류, 날짜)`` — 쿼리 1번."""
    return db.execute(
        select(OrderScheduleDate.kind, OrderScheduleDate.date).where(
            OrderScheduleDate.order_id == order_id, OrderScheduleDate.kind.in_(("construction", "as_visit")))
    ).all()


def fetch_day_kinds(db: Any, order_id: int, day: str) -> set[str]:
    """그 주문이 그날 가진 일정 종류 — 쿼리 1번."""
    return {str(k) for (k,) in db.execute(select(OrderScheduleDate.kind).where(
        OrderScheduleDate.order_id == order_id, OrderScheduleDate.date == day)).all()}
