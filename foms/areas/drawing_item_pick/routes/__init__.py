"""도면 제품 고르기의 주소."""

from __future__ import annotations

from typing import Any

from flask import Blueprint

from foms.areas.drawing_item_pick.routes.pick import pick
from foms.areas.drawing_item_pick.service.tags import drawing_item_tags

__all__ = ["BLUEPRINTS"]

drawing_item_pick_bp = Blueprint("drawing_item_pick", __name__)
drawing_item_pick_bp.add_url_rule("/api/orders/<int:order_id>/drawing/files/item", view_func=pick, methods=["POST"])


@drawing_item_pick_bp.app_context_processor
def screen_tags() -> dict[str, Any]:
    """도면 작업실이 도면마다 제품을 적을 때 부르는 함수. 여기서는 조회하지 않는다."""
    return {"drawing_item_tags": drawing_item_tags}


BLUEPRINTS = (drawing_item_pick_bp,)
