"""도면 단계로 들어온 협력사 주문과, 영발을 보내려 한 기록을 찾는 DB 읽기."""

from __future__ import annotations

import datetime
from collections.abc import Iterable

from models import ChannelDeliveryLog, Order, OrderEvent


def stage_entries(db, since: datetime.datetime, until: datetime.datetime) -> list[tuple[Order, OrderEvent]]:
    """그 사이에 저장되거나 실측을 마친 협력사 주문과 그 기록(먼저 들어온 것부터). 지우거나 취소한 주문은 뺀다."""
    return (
        db.query(Order, OrderEvent)
        .join(OrderEvent, OrderEvent.order_id == Order.id)
        .filter(Order.partner_org_id.isnot(None), Order.active_filter(), Order.status != "CANCELLED",
                OrderEvent.event_type.in_(("ORDER_CREATED", "MEASUREMENT_COMPLETED")),
                OrderEvent.created_at >= since, OrderEvent.created_at <= until)
        .order_by(OrderEvent.created_at.asc(), OrderEvent.id.asc())
        .all()
    )


def sources_with_status(db, source_type: str, source_ids: Iterable[int], statuses: Iterable[str]) -> set[int]:
    """그 종류의 보내기 기록 가운데 이 상태인 줄이 있는 주문 번호."""
    rows = db.query(ChannelDeliveryLog.source_id).filter(
        ChannelDeliveryLog.source_type == source_type, ChannelDeliveryLog.source_id.in_(list(source_ids)),
        ChannelDeliveryLog.status.in_(list(statuses)))
    return {row[0] for row in rows}
