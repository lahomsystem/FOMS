"""작업판 줄에 보일 파일과 올린 사람을 DB 에서 읽는다."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from models import OrderAttachment, User


def attachments_by_key(db: Any, order_id: int, keys: list[str]) -> dict[str, OrderAttachment]:
    """이 주문의 첨부 가운데 저장 key 가 ``keys`` 에 드는 것을 key 로 찾게 준다."""
    rows = (
        db.query(OrderAttachment)
        .filter(OrderAttachment.order_id == order_id, OrderAttachment.storage_key.in_(keys))
        .all()
    )
    return {attachment.storage_key: attachment for attachment in rows}


def user_names(db: Any, user_ids: Iterable[int]) -> dict[int, str]:
    """사람 번호마다 이름."""
    return dict(db.query(User.id, User.name).filter(User.id.in_(user_ids)).all())
