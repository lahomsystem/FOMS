"""네이버 연결 줄의 바깥 주문번호를 읽는다."""

from __future__ import annotations

from sqlalchemy.orm import Session

from models import ExternalOrderLink


def order_numbers_of_links(session: Session, link_ids: list[int]) -> list[str]:
    """그 줄들의 바깥 주문번호를 겹치지 않게 준다."""
    rows = session.query(ExternalOrderLink.external_order_no).filter(ExternalOrderLink.id.in_(link_ids)).distinct()
    return [row[0] for row in rows.all()]
