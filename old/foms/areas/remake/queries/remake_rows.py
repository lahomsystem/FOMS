"""재시공 카드에 싣는 사진을 읽는다."""

from __future__ import annotations

from typing import Any

from foms.areas.remake.schemas.remake_rows import VIEW_PREFIX
from foms.services.files.list_thumb import list_thumb_url
from models import OrderAttachment


def read_photos(db: Any, ids: list[int]) -> dict[int, dict[str, str]]:
    """첨부 번호 → 사진 주소(한 번에 읽기)."""
    if not ids:
        return {}
    rows = (db.query(OrderAttachment.id, OrderAttachment.order_id, OrderAttachment.storage_key)
            .filter(OrderAttachment.id.in_(sorted(set(ids)))).all())
    out = {}
    for att_id, order_id, key in rows:
        key = (key or "").strip()
        if key:
            view = VIEW_PREFIX + key
            out[int(att_id)] = {"order_id": int(order_id), "thumb_url": list_thumb_url(key) or view, "view_url": view}
    return out
