"""상담 AI 구역의 주소. 파일마다 내놓은 새 view 표를 하나로 모은다."""

from __future__ import annotations

from foms.areas.assistant.routes import edit_api, fix_api, panel_api, panel_page, pc_api, send_api, send_page, wam_page

__all__ = ["NEW_VIEWS"]

#: endpoint 이름 → 새 view.
NEW_VIEWS = {**edit_api.NEW_VIEWS, **fix_api.NEW_VIEWS, **panel_api.NEW_VIEWS, **panel_page.NEW_VIEWS, **pc_api.NEW_VIEWS, **send_api.NEW_VIEWS, **send_page.NEW_VIEWS, **wam_page.NEW_VIEWS}
