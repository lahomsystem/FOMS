"""remake_rows.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

from typing import Any

from foms.areas.remake.schemas import remake_state as rs
from foms.areas.remake.schemas.remake_rows import _VIEW_PREFIX
from foms.services.files.list_thumb import list_thumb_url
from models import OrderAttachment

#: 공장 화면에 보이는 상태(차례 = 화면 순서와 무관, 조건용).
FACTORY_STATUSES: tuple[str, ...] = (rs.TO_FACTORY, rs.MAKING)


def _photos(db: Any, ids: list[int]) -> dict[int, dict[str, str]]:
    """첨부 번호 → 사진 주소(한 번에 읽기)."""
    if not ids:
        return {}
    rows = (db.query(OrderAttachment.id, OrderAttachment.order_id, OrderAttachment.storage_key)
            .filter(OrderAttachment.id.in_(sorted(set(ids)))).all())
    out = {}
    for att_id, order_id, key in rows:
        key = (key or "").strip()
        if key:
            view = _VIEW_PREFIX + key
            out[int(att_id)] = {"order_id": int(order_id), "thumb_url": list_thumb_url(key) or view, "view_url": view}
    return out
