"""협력사에 보여 줄 시공 완료 사진과 AS 진행 — DB 읽고 쓰기."""

from __future__ import annotations

from typing import Any

from foms.areas.partner_portal.schemas.completion import CONSTRUCTION_CATEGORY, CompletionPhotoError, MAX_REF_PHOTOS
from models import OrderAttachment


def pick_construction_photos(db, order_id: int, raw_ids: list[Any]) -> list[tuple[int, str]]:
    """AS 접수에 붙일 완공 사진 id 들을 검사한다. 반환 ``[(id, filename)]``(고른 순서, 중복 제거).

    Raises:
        CompletionPhotoError: 숫자가 아니거나, 이 주문의 완공 사진이 아니거나, 너무 많을 때.
    """
    ids: list[int] = []
    for raw in raw_ids or []:
        try:
            value = int(str(raw).strip())
        except (TypeError, ValueError):
            raise CompletionPhotoError("고른 완공 사진이 올바르지 않습니다. 화면을 새로고침해 주세요.")
        if value not in ids:
            ids.append(value)
    if len(ids) > MAX_REF_PHOTOS:
        raise CompletionPhotoError(f"완공 사진은 {MAX_REF_PHOTOS}장까지 고를 수 있습니다.")
    if not ids:
        return []
    rows = (
        db.query(OrderAttachment.id, OrderAttachment.filename)
        .filter(OrderAttachment.id.in_(ids), OrderAttachment.order_id == order_id,
                OrderAttachment.category == CONSTRUCTION_CATEGORY)
        .all()
    )
    found = {r.id: r.filename for r in rows}
    if len(found) != len(ids):
        raise CompletionPhotoError("고른 완공 사진이 올바르지 않습니다. 화면을 새로고침해 주세요.")
    return [(i, found[i]) for i in ids]
