"""주문 하나를 처리하는 창의 주소."""

from __future__ import annotations

from flask import Response, render_template

from foms.areas.my_tasks.routes.gate import for_sales
from foms.areas.my_tasks.service.dialogs import AlreadyHandled, NotMyOrder, dialog_values
from foms.core.answers import done, refused
from foms.core.auth import current_user
from foms.core.db import get_db

__all__ = ["order_dialogs"]


@for_sales
def order_dialogs(order_id: int) -> Response | tuple[Response, int]:
    """그 주문의 보내기 창과 고객컨펌 창을 답한다."""
    try:
        values = dialog_values(get_db(), current_user(), order_id)
    except NotMyOrder:
        return refused("주문을 찾을 수 없습니다.", 404)
    except AlreadyHandled:
        return refused("이미 처리된 도면입니다. 목록을 다시 불러왔습니다.", 409)
    return done({"html": render_template("my_tasks/dialogs.html", **values)})
