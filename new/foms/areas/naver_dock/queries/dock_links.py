"""네이버 창이 쓰는 연결 줄을 읽는다."""

from __future__ import annotations

from typing import Any, Optional

from foms.areas.naver.service.constants import CHANNEL
from models import ExternalOrderLink


def naver_link(db: Any, link_id: int) -> Optional[ExternalOrderLink]:
    """네이버 연결 줄 하나. 없으면 ``None``."""
    return (
        db.query(ExternalOrderLink)
        .filter(ExternalOrderLink.id == link_id, ExternalOrderLink.channel == CHANNEL)
        .first()
    )


def links_of_order(db: Any, order_id: int) -> list[ExternalOrderLink]:
    """우리 주문 하나에 붙은 네이버 연결 줄 전부. 수집한 차례로 준다."""
    return (
        db.query(ExternalOrderLink)
        .filter(
            ExternalOrderLink.channel == CHANNEL,
            ExternalOrderLink.order_id == order_id,
        )
        .order_by(ExternalOrderLink.id.asc())
        .all()
    )


def item_nos_of_order(db: Any, order_id: int) -> set[str]:
    """우리 주문 하나에 붙은 네이버 상품주문 번호 전부."""
    rows = (
        db.query(ExternalOrderLink.external_id)
        .filter(ExternalOrderLink.channel == CHANNEL,
                ExternalOrderLink.order_id == order_id)
        .all()
    )
    return {row.external_id for row in rows}
