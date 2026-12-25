"""주문의 담당을 정하고 푼다 — DB 를 읽고 쓰는 곳."""

from __future__ import annotations

from sqlalchemy.orm import Session

from models import OrderAssignment


def _active_query(session: Session, order_id: int, domain: str):
    """(order, domain) 의 active 배정 row 쿼리."""
    return session.query(OrderAssignment).filter(
        OrderAssignment.order_id == order_id,
        OrderAssignment.domain == domain,
        OrderAssignment.active.is_(True),
    )
