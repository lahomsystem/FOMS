"""정산 요약이 셈할 주문을 읽는다."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session, scoped_session

from foms.areas.settlement.queries.orders import (
    DEFAULT_CHANNEL,
    channel_map,
    fetch_order_rows,
    for_partner,
    live_order_filters,
)
from models import Order

__all__ = ["fetch_stage_orders", "fetch_summary_orders"]

#: 할 일이 끝난 진행 단계.
_FINISHED_STAGES = ("COMPLETED", "AS_COMPLETED")


def fetch_summary_orders(db: Session | scoped_session, partner_org: str = "") -> list[tuple[Any, str]]:
    """지우지 않은 ERP 주문과 저마다의 판매 채널을 읽는다.

    시공이 끝나지 않은 주문도 들어 있다. 예상 매출이 그 주문까지 세기 때문이다.
    """
    criteria = live_order_filters(partner_org)
    channels = channel_map(db, criteria)
    columns = (Order.id, Order.status, Order.manager_name, Order.as_axis_status)
    return [
        (order, channels.get(int(order.id), DEFAULT_CHANNEL))
        for order in fetch_order_rows(db, columns, criteria)
    ]


def fetch_stage_orders(db: Session | scoped_session, partner_org: str = "") -> list[Any]:
    """진행 단계가 적혀 있고 아직 끝나지 않은 주문의 단계와 문서를 읽는다."""
    in_progress = (Order.erp_stage_code.isnot(None), ~Order.erp_stage_code.in_(_FINISHED_STAGES))
    criteria = for_partner((*live_order_filters(), *in_progress), partner_org)
    return fetch_order_rows(db, (Order.erp_stage_code,), criteria)
