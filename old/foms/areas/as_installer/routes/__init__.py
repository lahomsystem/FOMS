"""AS 기사 화면의 주소. 파일마다 내놓은 새 view 표를 하나로 모은다."""

from __future__ import annotations

from foms.areas.as_installer.routes import board, done, page, verdict

__all__ = ["NEW_VIEWS"]

#: endpoint 이름 → 새 view.
NEW_VIEWS = {**board.NEW_VIEWS, **done.NEW_VIEWS, **page.NEW_VIEWS, **verdict.NEW_VIEWS}
