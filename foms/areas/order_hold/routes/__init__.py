"""주문 보류의 주소."""

from __future__ import annotations

from typing import Any

from flask import Blueprint

from foms.areas.order_hold.routes.partner import partner_change, partner_hold, partner_release, partner_show
from foms.areas.order_hold.routes.staff import change, hold, release, show
from foms.services.order_hold.access import enabled
from foms.services.order_hold.work import hold_of

__all__ = ["BLUEPRINTS", "order_hold_bp"]

order_hold_bp = Blueprint("order_hold", __name__)
STAFF, PARTNER = "/api/orders/<int:order_id>/hold", "/api/partner/orders/<int:order_id>/hold"
order_hold_bp.add_url_rule(STAFF, view_func=show)
order_hold_bp.add_url_rule(STAFF, view_func=hold, methods=["POST"])
order_hold_bp.add_url_rule(STAFF, view_func=change, methods=["PATCH"])
order_hold_bp.add_url_rule(f"{STAFF}/release", view_func=release, methods=["POST"])
order_hold_bp.add_url_rule(PARTNER, view_func=partner_show)
order_hold_bp.add_url_rule(PARTNER, view_func=partner_hold, methods=["POST"])
order_hold_bp.add_url_rule(PARTNER, view_func=partner_change, methods=["PATCH"])
order_hold_bp.add_url_rule(f"{PARTNER}/release", view_func=partner_release, methods=["POST"])


@order_hold_bp.app_context_processor
def screen_flag() -> dict[str, Any]:
    """화면이 보류 단추를 실을지 정할 때 보는 값과, 출고 화면이 주문의 보류를 읽는 함수. 조회하지 않는다."""
    return {"flag_order_hold": enabled(), "hold_of": hold_of}


BLUEPRINTS = (order_hold_bp,)
