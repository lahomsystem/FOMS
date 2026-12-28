"""회사 관리 구역의 주소. 파일마다 내놓은 새 view 표를 하나로 모은다."""

from __future__ import annotations

from foms.areas.company_admin.routes import drafts, home, team_menus, user_edit, users

__all__ = ["NEW_VIEWS"]

#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    **home.NEW_VIEWS,
    **users.NEW_VIEWS,
    **user_edit.NEW_VIEWS,
    **drafts.NEW_VIEWS,
    **team_menus.NEW_VIEWS,
}
