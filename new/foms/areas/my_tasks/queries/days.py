"""주문에 잡힌 날들을 읽는다."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Collection

from sqlalchemy.orm import Session, scoped_session

from models import Order, OrderScheduleDate

__all__ = ["measured_days", "schedule_rows"]


def schedule_rows(
    db: Session | scoped_session, order_ids: Collection[int]
) -> dict[int, list[OrderScheduleDate]]:
    """주문마다 일정 줄 전부. 지난 날도 읽는다. 줄이 없는 주문은 빠진다."""
    found: dict[int, list[OrderScheduleDate]] = defaultdict(list)
    if order_ids:
        rows = db.query(OrderScheduleDate).filter(OrderScheduleDate.order_id.in_(order_ids))
        for row in rows:
            found[row.order_id].append(row)
    return dict(found)


def measured_days(
    db: Session | scoped_session, order_ids: Collection[int]
) -> dict[int, list[str]]:
    """주문마다 지금 잡힌 실측일. 지운 주문은 읽지 않는다."""
    found: dict[int, list[str]] = defaultdict(list)
    if order_ids:
        rows = (
            db.query(OrderScheduleDate.order_id, OrderScheduleDate.date)
            .join(Order, Order.id == OrderScheduleDate.order_id)
            .filter(
                OrderScheduleDate.order_id.in_(order_ids),
                OrderScheduleDate.kind == "measurement",
                Order.active_filter(),
            )
        )
        for order_id, day in rows:
            found[order_id].append(day)
    return dict(found)
