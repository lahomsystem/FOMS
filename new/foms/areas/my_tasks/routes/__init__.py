"""영업 '내 할 일'의 주소."""

from __future__ import annotations

from flask import Blueprint

from foms.areas.my_tasks.routes.board import my_tasks_list
from foms.areas.my_tasks.routes.dialogs import order_dialogs
from foms.areas.my_tasks.service.access import shown_to
from foms.core.auth import current_user

__all__ = ["BLUEPRINTS", "my_tasks_bp"]

my_tasks_bp = Blueprint("my_tasks", __name__)
my_tasks_bp.add_url_rule("/api/my-tasks", view_func=my_tasks_list)
my_tasks_bp.add_url_rule("/api/my-tasks/orders/<int:order_id>/dialogs", view_func=order_dialogs)


@my_tasks_bp.app_context_processor
def shell_flag() -> dict[str, bool]:
    """모든 화면의 공용 틀이 단추를 실을지 정할 때 보는 값. 조회하지 않는다."""
    return {"flag_my_tasks": shown_to(current_user())}


BLUEPRINTS = (my_tasks_bp,)
