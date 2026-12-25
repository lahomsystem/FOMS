"""회사 관리 구역의 주소. 파일마다 내놓은 새 view 표를 하나로 모은다."""

from __future__ import annotations

from foms.areas.company_admin.routes import user_edit, users

__all__ = ["NEW_VIEWS"]

#: endpoint 이름 → 새 view.
NEW_VIEWS = {**users.NEW_VIEWS, **user_edit.NEW_VIEWS}
