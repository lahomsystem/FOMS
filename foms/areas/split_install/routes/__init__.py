"""분할시공의 주소와, 모든 템플릿에서 부르는 화면 조각."""

from __future__ import annotations

from typing import Any

from flask import Blueprint

from foms.areas.split_install.routes.assign import assign, show
from foms.areas.split_install.service.screen import order_screen
from foms.areas.split_install.service.view import split_install
from foms.core.auth import current_user

__all__ = ["BLUEPRINTS"]

split_install_bp = Blueprint("split_install", __name__)
split_install_bp.add_url_rule("/api/orders/<int:order_id>/split", view_func=show)
split_install_bp.add_url_rule("/api/orders/<int:order_id>/split/drawings", view_func=assign, methods=["POST"])


@split_install_bp.app_context_processor
def screen_parts() -> dict[str, Any]:
    """옛 화면과 새 화면이 함께 부르는 함수. 여기서는 조회하지 않는다."""
    return {"split_install": split_install, "split_order_screen": lambda order: order_screen(order, current_user())}


BLUEPRINTS = (split_install_bp,)
