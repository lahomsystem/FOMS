"""추가 항목 프리셋의 주소."""

from __future__ import annotations

from flask import Blueprint

from foms.areas.order_extras.routes.presets import presets_list, presets_save

__all__ = ["BLUEPRINTS"]

order_extras_bp = Blueprint("order_extras", __name__)
order_extras_bp.add_url_rule("/api/order-extras/presets", view_func=presets_list)
order_extras_bp.add_url_rule("/api/order-extras/presets", view_func=presets_save, methods=["POST"])

BLUEPRINTS = (order_extras_bp,)
