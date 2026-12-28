"""AS 화면 구역의 주소."""

from __future__ import annotations

from foms.areas.as_board.routes import page, panels

__all__ = ["NEW_VIEWS"]

#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "erp_as_page.erp_as_dashboard": page.erp_as_dashboard,
    "erp_as_page.erp_as_card_detail": panels.erp_as_card_detail,
    "erp_as_page.erp_as_timeline": panels.erp_as_timeline,
}
