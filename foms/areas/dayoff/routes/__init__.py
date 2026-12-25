"""휴무 신청 구역의 주소. 파일마다 내놓은 새 view 표를 하나로 모은다."""

from __future__ import annotations

from foms.areas.dayoff.routes import admin, mine

__all__ = ["NEW_VIEWS"]

#: endpoint 이름 → 새 view.
NEW_VIEWS = {**admin.NEW_VIEWS, **mine.NEW_VIEWS}
