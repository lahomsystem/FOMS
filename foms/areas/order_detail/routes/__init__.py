"""주문 상세 구역의 주소. 옛 주소마다 새 view 를 잇는다."""

from __future__ import annotations

from foms.areas.order_detail.routes import api, fragment, page

__all__ = ["NEW_VIEWS"]

#: 옛 endpoint 이름 → 새 view.
NEW_VIEWS = {
    "erp_dashboard.erp_order_mobile_detail": page.erp_order_mobile_detail,
    "erp_dashboard.erp_order_label": page.erp_order_label,
    "foms_fragment.order_timeline_fragment": fragment.order_timeline_fragment,
    "orders.api_order_call_log": api.api_order_call_log,
    "orders.api_order_qr_svg": api.api_order_qr_svg,
}
