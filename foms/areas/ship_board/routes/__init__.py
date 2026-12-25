"""출고 일정판 구역의 주소. 파일마다 내놓은 새 view 표를 하나로 모은다."""

from __future__ import annotations

from foms.areas.ship_board.routes import page, partner_request, sheet

__all__ = ["NEW_VIEWS"]

#: endpoint 이름 → 새 view.
NEW_VIEWS = {**page.NEW_VIEWS, **partner_request.NEW_VIEWS, **sheet.NEW_VIEWS}
