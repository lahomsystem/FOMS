"""취소 · 반품을 살필 연결 줄과 그 주문의 담당자를 읽는다."""

from __future__ import annotations

from sqlalchemy.orm import Session

from models import ExternalOrderLink, OrderAssignment, User


def links_by_external_ids(session: Session, external_ids: list[str], *, channel: str) -> list[ExternalOrderLink]:
    """이 상품주문번호들로 이미 모아 둔 연결 줄."""
    return (
        session.query(ExternalOrderLink)
        .filter(ExternalOrderLink.channel == channel,
                ExternalOrderLink.external_id.in_(external_ids))
        .all()
    )


def active_sales_holders(session: Session, order_id: int) -> list[User]:
    """주문을 맡은 영업 담당자 가운데 지금 쓰고 있는 계정."""
    rows = (
        session.query(OrderAssignment)
        .filter(
            OrderAssignment.order_id == order_id,
            OrderAssignment.domain == "SALES",
            OrderAssignment.active.is_(True),
        )
        .all()
    )
    assigned_ids = [int(row.user_id) for row in rows]
    if not assigned_ids:
        return []
    return (
        session.query(User)
        .filter(User.id.in_(assigned_ids), User.is_active.is_(True))
        .all()
    )
