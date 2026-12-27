"""날마다 시공 건수와 시공자 이름 칸을 읽는다."""

from __future__ import annotations

from collections.abc import Collection
from typing import Any

from sqlalchemy import distinct, func, not_

from foms.services.production.ship_dates import on_loading_condition
from models import Order, OrderScheduleDate


def _construction_rows(base: Any, date_strs: list[str]) -> Any:
    """그 날들의 시공 일정 줄(지방 상차 주문은 뺀다 — 그 주문은 시공일 전부가 별도)."""
    return (base.join(OrderScheduleDate, OrderScheduleDate.order_id == Order.id)
            .filter(OrderScheduleDate.kind == "construction", OrderScheduleDate.date.in_(date_strs),
                    not_(on_loading_condition())))


def construction_counts(base: Any, date_strs: list[str]) -> dict[str, int]:
    """날짜마다 시공 주문 수. 시공이 없는 날은 열쇠가 없다."""
    rows = (_construction_rows(base, date_strs)
            .with_entities(OrderScheduleDate.date, func.count(distinct(Order.id)))
            .group_by(OrderScheduleDate.date).all())
    return {str(day): int(n or 0) for day, n in rows}


def construction_worker_rows(base: Any, date_strs: list[str], main_key: str) -> list[Any]:
    """시공 줄마다 ``(주문 번호, 날짜, 시공자 칸, 본 시공자 칸)``. 주문 문서를 통째로 싣지 않고 이름 칸만 읽는다.

    Args:
        base: 달력에 올릴 주문을 고른 쿼리.
        date_strs: 'YYYY-MM-DD' 목록.
        main_key: 주문 문서 ``shipment`` 안 본 시공자 칸 이름. AS 접수가 시공자 칸을 비운 주문은 이 칸의 이름으로 가른다.
    """
    shipment = Order.structured_data["shipment"]
    return (_construction_rows(base, date_strs)
            .with_entities(Order.id, OrderScheduleDate.date, shipment["construction_workers"], shipment[main_key]).all())


def orders_by_id(base: Any, order_ids: Collection[int]) -> dict[int, Order]:
    """``base`` 안에서 번호로 고른 주문."""
    return {order.id: order for order in base.filter(Order.id.in_(sorted(order_ids))).all()}
