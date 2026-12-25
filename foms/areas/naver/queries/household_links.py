"""한 집을 묶는 데 쓰는 네이버 연결 줄을 읽는다."""

from __future__ import annotations

from typing import Optional

from sqlalchemy.orm import Session

from models import ExternalOrderLink


def link_by_id(session: Session, link_id: int, *, channel: str) -> Optional[ExternalOrderLink]:
    """그 채널의 연결 줄 하나. 없으면 ``None``."""
    return (
        session.query(ExternalOrderLink)
        .filter(ExternalOrderLink.id == link_id, ExternalOrderLink.channel == channel)
        .first()
    )


def links_with_order_no(session: Session, order_no: str, *, channel: str) -> list[ExternalOrderLink]:
    """바깥 주문번호가 같은 연결 줄 전부를 수집한 차례로 읽는다."""
    return (
        session.query(ExternalOrderLink)
        .filter(ExternalOrderLink.channel == channel,
                ExternalOrderLink.external_order_no == order_no)
        .order_by(ExternalOrderLink.id.asc())
        .all()
    )
