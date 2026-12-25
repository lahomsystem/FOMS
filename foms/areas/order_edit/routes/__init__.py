"""주문 고치기 구역의 주소. 옛 주소마다 새 view 를 잇는다."""

from __future__ import annotations

from foms.areas.order_edit.routes import fragment, page

__all__ = ["NEW_VIEWS"]

#: 옛 endpoint 이름 → 새 view.
NEW_VIEWS = {
    "order_edit.redirect_legacy_erp_order_detail": page.redirect_legacy_erp_order_detail,
    "order_edit.edit_order": page.edit_order,
    "foms_fragment.order_edit_fragment": fragment.order_edit_fragment,
}
