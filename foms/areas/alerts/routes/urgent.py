"""급한 호출을 보낼 사람을 고르고 보내는 주소."""

from __future__ import annotations

from typing import Any

from flask import jsonify, request, session

from foms.areas.alerts.queries.urgent import order_of, user_of
from foms.areas.alerts.routes.answers import Answer, send_and_answer, with_message
from foms.areas.alerts.routes.guard import notification_write_guard
from foms.areas.alerts.service.urgent import send_urgent_call
from foms.areas.alerts.service.urgent_targets import urgent_targets
from foms.core.auth import current_user, login_required
from foms.core.db import get_db
from foms.services.auth.freelancer_lists import is_list_freelancer
from foms.services.error_logging import log_handled_exception
from foms.services.orders.order_mutation_policy import user_can_read_order


@login_required
def api_urgent_targets():
    """급한 호출 창에 띄울 사람들. 로그인한 사람이면 누구나 받는다."""
    try:
        db = get_db()
        user = current_user()
        if not user:
            return jsonify(with_message("사용자 정보를 찾을 수 없습니다.")), 404
        targets = urgent_targets(db, session.get("user_id"), freelancer=is_list_freelancer(user))
        return jsonify({"success": True, "targets": targets})
    except Exception:  # noqa: BLE001 — 어떤 오류든 기록하고 정한 글로 답한다
        log_handled_exception()
        return jsonify(with_message("부를 사람 목록을 불러오지 못했습니다. 잠시 뒤 다시 해 주세요.")), 500


@login_required
@notification_write_guard
def api_urgent_call():
    """급한 호출을 보낸다. 주문은 골라도 되고 안 골라도 된다.

    본문은 ``{target_user_ids: [번호], message: 까닭, order_id?: 번호}``. 한 사람만 부를 때는
    ``target_user_id`` 로 보내도 된다.
    """
    data = request.get_json(silent=True) or {}
    if not isinstance(data, dict):
        return jsonify(with_message("올바르지 않은 요청입니다.")), 400
    raw = data.get("order_id")
    order_id = None
    if raw not in (None, ""):
        try:
            order_id = int(raw)
        except (TypeError, ValueError):
            return jsonify(with_message("올바르지 않은 주문입니다.")), 400
    return send_and_answer(lambda db: _call(db, data, order_id), "긴급 호출을 보내지 못했습니다. 잠시 뒤 다시 해 주세요.")


def _call(db: Any, data: dict[str, Any], order_id: int | None) -> Answer:
    sender = user_of(db, session.get("user_id"))
    if not sender:
        return with_message("사용자 정보를 찾을 수 없습니다."), 404
    order = None
    if order_id is not None:
        order = order_of(db, order_id)
        if not order:
            return with_message("주문을 찾을 수 없습니다."), 404
        if not user_can_read_order(sender, order):
            return with_message("이 주문의 긴급 호출 권한이 없습니다."), 403
    return send_urgent_call(db, sender, data, order=order)


NEW_VIEWS = {
    "notifications.api_urgent_targets": api_urgent_targets,
    "notifications.api_urgent_call": api_urgent_call,
}
