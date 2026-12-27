"""도면 파일을 지워도 되는지 가릴 때 쓸 자료를 DB 에서 읽는다."""

from __future__ import annotations

from typing import Any

from sqlalchemy import or_

from models import OrderAttachment, ProductionInspectPhoto


def live_attachment_keys(
    db: Any, order_id: int, keys: list[str], excluded_ids: list[int],
) -> list[tuple[str | None, str | None]]:
    """``keys`` 를 본문이나 작은 그림으로 쓰는 살아 있는 첨부 행의 두 key(쿼리 1회). ``excluded_ids`` 행은 뺀다."""
    q = db.query(OrderAttachment.storage_key, OrderAttachment.thumbnail_key).filter(
        OrderAttachment.order_id == order_id,
        OrderAttachment.deleted_at.is_(None),
        or_(OrderAttachment.storage_key.in_(keys), OrderAttachment.thumbnail_key.in_(keys)),
    )
    if excluded_ids:
        q = q.filter(OrderAttachment.id.notin_(excluded_ids))
    return [(storage_key, thumbnail_key) for storage_key, thumbnail_key in q.all()]


def live_inspect_photo_keys(db: Any, order_id: int, keys: list[str]) -> set[str]:
    """``keys`` 가운데 살아 있는 최종 검수 사진이 쓰는 것(쿼리 1회)."""
    rows = db.query(ProductionInspectPhoto.storage_key).filter(
        ProductionInspectPhoto.order_id == order_id,
        ProductionInspectPhoto.deleted_at.is_(None),
        ProductionInspectPhoto.storage_key.in_(keys),
    )
    return {storage_key for (storage_key,) in rows}
