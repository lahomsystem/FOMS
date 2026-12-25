"""회사 지식의 주소. 파일마다 내놓은 새 view 표를 하나로 모은다."""

from __future__ import annotations

from foms.areas.knowledge.routes import ask_api, change_api, pages, read_api, review_api

__all__ = ["NEW_VIEWS"]

#: 옛 endpoint 이름 → 새 view.
NEW_VIEWS = {
    **pages.NEW_VIEWS, **read_api.NEW_VIEWS, **review_api.NEW_VIEWS, **ask_api.NEW_VIEWS, **change_api.NEW_VIEWS,
}
