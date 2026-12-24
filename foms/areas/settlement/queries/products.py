"""제품별 매출 집계가 읽는 주문."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session, scoped_session

from foms.areas.settlement.queries.orders import (
    ARRAY_ITEMS,
    channel_map,
    fetch_order_rows,
    live_order_filters,
)
from foms.areas.settlement.schemas import DocSpec
from models import Order

__all__ = ["PRODUCTS_SD_SPEC", "fetch_product_orders"]

#: 제품별 집계가 읽는 자리. 값이 `None` 이면 그 자리를 통째로 남긴다.
PRODUCTS_SD_SPEC: DocSpec = {
    "items": {ARRAY_ITEMS: {"price": None, "product_name": None}},
    "totals": None,
    "parties": {"orderer": {"name": None}},
    "payment": None,
    "payments": None,
    "schedule": {"construction": {"date": None}},
}


def fetch_product_orders(
    db: Session | scoped_session, partner_org: str = ""
) -> tuple[dict[int, str], list[Any]]:
    """주문 번호별 바깥 판매 채널과, 지우지 않은 ERP 주문의 (번호, 상태, 줄인 문서) 줄."""
    criteria = live_order_filters(partner_org)
    channels = channel_map(db, criteria)
    rows = fetch_order_rows(db, (Order.id, Order.status), criteria, spec=PRODUCTS_SD_SPEC)
    return channels, rows
