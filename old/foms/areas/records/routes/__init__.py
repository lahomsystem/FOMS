"""기록 보기 구역의 주소. 파일마다 내놓은 새 view 표를 하나로 모은다."""

from __future__ import annotations

from foms.areas.records.routes import changes, file_access, security

__all__ = ["NEW_VIEWS"]

#: endpoint 이름 → 새 view.
NEW_VIEWS = {**security.NEW_VIEWS, **file_access.NEW_VIEWS, **changes.NEW_VIEWS}
