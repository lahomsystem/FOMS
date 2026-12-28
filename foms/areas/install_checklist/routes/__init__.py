"""시공 체크리스트의 주소."""

from __future__ import annotations

from flask import Blueprint

from foms.areas.install_checklist.routes.lists import check_row, desk
from foms.services.install_checklist.access import enabled

__all__ = ["BLUEPRINTS", "install_checklist_bp"]

install_checklist_bp = Blueprint("install_checklist", __name__)
install_checklist_bp.add_url_rule("/api/orders/<int:order_id>/install-checklist", view_func=desk)
install_checklist_bp.add_url_rule("/api/orders/<int:order_id>/install-checklist/check", view_func=check_row, methods=["POST"])


@install_checklist_bp.app_context_processor
def screen_flag() -> dict[str, bool]:
    """도면 마법사와 시공 화면이 체크리스트를 실을지 정할 때 보는 값. 조회하지 않는다."""
    return {"flag_install_checklist": enabled()}


BLUEPRINTS = (install_checklist_bp,)
