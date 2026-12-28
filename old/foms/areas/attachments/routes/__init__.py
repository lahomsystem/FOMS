"""주문 첨부 구역의 주소. 파일마다 내놓은 새 view 표를 하나로 모은다."""

from __future__ import annotations

from foms.areas.attachments.routes import direct_upload, edit, listing, remove, search, upload

__all__ = ["NEW_VIEWS"]

#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    **listing.NEW_VIEWS,
    **upload.NEW_VIEWS,
    **direct_upload.NEW_VIEWS,
    **edit.NEW_VIEWS,
    **remove.NEW_VIEWS,
    **search.NEW_VIEWS,
}
