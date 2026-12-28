"""영업이 AS 물건을 들고 가는 실측 주문의 날을 읽는다."""

from __future__ import annotations

from typing import Any, Collection

from sqlalchemy import func

from models import Order, OrderScheduleDate


def first_measure_days(db: Any, order_ids: Collection[int]) -> dict[int, str]:
    """주문마다 지금 잡힌 가장 이른 실측일. 지운 주문과 실측일이 없는 주문은 빠진다."""
    rows = (
        db.query(OrderScheduleDate.order_id, func.min(OrderScheduleDate.date))
        .join(Order, Order.id == OrderScheduleDate.order_id)
        .filter(OrderScheduleDate.order_id.in_(order_ids), OrderScheduleDate.kind == "measurement", Order.active_filter())
        .group_by(OrderScheduleDate.order_id)
    )
    return dict(rows.all())
