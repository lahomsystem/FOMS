from __future__ import annotations

from foms.areas.notice_board.routes import admin_api, admin_pages, api, pages

__all__ = ["NEW_VIEWS"]

#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    **admin_api.NEW_VIEWS,
    **admin_pages.NEW_VIEWS,
    **api.NEW_VIEWS,
    **pages.NEW_VIEWS,
}
