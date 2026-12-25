"""도면 상세 구역의 주소. 옛 주소마다 새 view 를 잇는다."""

from __future__ import annotations

from foms.areas.drawing_detail.routes import blueprint, detail_page

__all__ = ["NEW_VIEWS"]

#: 옛 endpoint 이름 → 새 view.
NEW_VIEWS = {
    "erp_orders_blueprint.api_blueprint_complete": blueprint.api_blueprint_complete,
    "erp_orders_blueprint.api_delete_blueprint": blueprint.api_delete_blueprint,
    "erp_orders_blueprint.api_get_blueprint": blueprint.api_get_blueprint,
    "erp_orders_blueprint.api_upload_blueprint": blueprint.api_upload_blueprint,
    "erp_drawing_workbench.erp_drawing_workbench_detail": detail_page.erp_drawing_workbench_detail,
}
