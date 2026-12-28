"""네이버 상품주문번호로 이미 모아 둔 연결 줄을 읽는다."""

from __future__ import annotations

from typing import Optional

from sqlalchemy.orm import Session

from models import ExternalOrderLink


def collected_external_ids(session: Session, external_ids: list[str], *, channel: str) -> set[str]:
    """상품주문번호 가운데 연결 줄이 이미 있는 것만 한 번에 읽어 고른다."""
    rows = (
        session.query(ExternalOrderLink.external_id)
        .filter(
            ExternalOrderLink.channel == channel,
            ExternalOrderLink.external_id.in_(external_ids),
        )
        .all()
    )
    return {row[0] for row in rows}


def link_by_external_id(session: Session, external_id: str, *, channel: str) -> Optional[ExternalOrderLink]:
    """그 상품주문번호의 연결 줄 하나. 없으면 ``None``."""
    return (
        session.query(ExternalOrderLink)
        .filter(ExternalOrderLink.channel == channel, ExternalOrderLink.external_id == external_id)
        .first()
    )
