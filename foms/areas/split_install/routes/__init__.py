"""분할시공 화면 조각을 모든 템플릿에서 부를 수 있게 한다."""

from __future__ import annotations

from typing import Any

from flask import Blueprint

from foms.areas.split_install.service.view import split_install

__all__ = ["BLUEPRINTS"]

split_install_bp = Blueprint("split_install", __name__)


@split_install_bp.app_context_processor
def screen_parts() -> dict[str, Any]:
    """옛 화면과 새 화면이 함께 부르는 함수. 여기서는 조회하지 않는다."""
    return {"split_install": split_install}


BLUEPRINTS = (split_install_bp,)
