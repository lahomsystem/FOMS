"""도면 작업 목록 구역의 주소. 옛 주소마다 새 view 를 잇는다."""

from __future__ import annotations

from foms.areas.drawing_workbench.routes import as_search, list_page, request_drawer, tablet_sheet

__all__ = ["NEW_VIEWS"]

#: 옛 endpoint 이름 → 새 view.
NEW_VIEWS = {
    "drawing_as_search.api_as_search": as_search.api_as_search,
    "erp_drawing_workbench.erp_drawing_workbench_dashboard": list_page.erp_drawing_workbench_dashboard,
    "drawing_request_drawer.api_request_drawer": request_drawer.api_request_drawer,
    "drawing_request_drawer.api_request_drawer_dismiss": request_drawer.api_request_drawer_dismiss,
    "erp_drawing_workbench.erp_drawing_workbench_tablet_sheet": tablet_sheet.erp_drawing_workbench_tablet_sheet,
}
