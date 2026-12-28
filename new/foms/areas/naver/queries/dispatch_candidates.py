"""그날 실측한 주문 가운데 네이버 원본이 붙지 않은 주문을 읽는다."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from models import ExternalOrderLink, Order


def linked_order_ids(session: Session, order_ids: list[int], *, channel: str) -> set[int]:
    """받은 주문 가운데 그 채널의 연결 줄이 붙은 주문 id."""
    rows = (
        session.query(ExternalOrderLink.order_id)
        .filter(ExternalOrderLink.channel == channel,
                ExternalOrderLink.order_id.in_(order_ids))  # perf-ok: 당일 실측분을 한꺼번에 읽음
        .all()
    )
    return {row[0] for row in rows if row[0]}


def order_origins(session: Session, order_ids: list[int]) -> list[Any]:
    """주문마다 id · 고객명 · 접수일 · 주문 문서. 발주사가 주문 문서에 있어 문서까지 읽는다."""
    return (
        session.query(Order.id, Order.customer_name, Order.received_date,
                      Order.structured_data)
        .filter(Order.id.in_(order_ids))  # perf-ok: 당일 실측분을 한꺼번에 읽음
        .all()
    )
