"""종 알림 목록 · 안 읽은 수 · 바로 띄울 알림을 주는 주소."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from flask import jsonify, request, session

from foms.areas.alerts.queries.bell import listed_alerts, order_data_of, unread_count
from foms.areas.alerts.routes.answers import with_error, with_message
from foms.areas.alerts.service.bell import (
    badge_count,
    bell_row,
    interrupts_to_show,
    urgent_to_show,
)
from foms.areas.notify.service.link_target import viewer_flags
from foms.areas.notify.service.shared import is_notification_muted, user_id_is_muted
from foms.core.auth import current_user, login_required
from foms.core.db import get_db
from foms.services.error_logging import log_handled_exception


@login_required
def api_notifications_list():
    """내 알림 목록. ``unread_only`` 와 ``limit`` 을 받는다."""
    try:
        db = get_db()
        user_id = session.get("user_id")
        user = current_user()
        if not user:
            return jsonify(with_message("사용자 정보를 찾을 수 없습니다.")), 404
        if is_notification_muted(user):  # 시공팀은 알림을 받지 않는다
            return jsonify({"success": True, "notifications": [], "unread_count": 0})

        unread_only = request.args.get("unread_only", "false").lower() == "true"
        rows = listed_alerts(db, user_id, unread_only=unread_only, limit=int(request.args.get("limit", 20)))
        unread = unread_count(db, user_id)
        orders = order_data_of(db, [notification for notification, _state in rows])
        phone, freelancer = viewer_flags(user, request)
        return jsonify({
            "success": True,
            "notifications": [
                bell_row(notification, state, orders.get(notification.order_id, {}), user, phone=phone, freelancer=freelancer)
                for notification, state in rows
            ],
            "unread_count": unread,
        })
    except Exception:  # noqa: BLE001 — 어떤 오류든 기록하고 정한 글로 답한다
        log_handled_exception()
        return jsonify(with_message("알림을 불러오지 못했습니다. 잠시 뒤 다시 해 주세요.")), 500


@login_required
def api_notifications_badge():
    """종에 띄울 안 읽은 알림 수."""
    try:
        return jsonify({"success": True, "count": badge_count(session.get("user_id"))})
    except Exception:  # noqa: BLE001 — 숫자를 못 세어도 화면은 떠야 한다
        log_handled_exception()
        return jsonify({"success": True, "count": 0})


def _items_to_show(pick: Callable[[Any, Any], list[dict[str, Any]]]) -> Any:
    """로그인한 사람에게 다시 띄울 알림을 ``pick`` 으로 골라 답한다. 알림을 받지 않는 팀이면 비어 있다."""
    try:
        user_id = session.get("user_id")
        items: list[dict[str, Any]] = []
        if user_id is not None:
            db = get_db()
            if not user_id_is_muted(db, user_id):
                items = pick(db, user_id)
        return jsonify({"success": True, "data": {"items": items}, "error": None})
    except Exception:  # noqa: BLE001 — 어떤 오류든 기록하고 정한 글로 답한다
        log_handled_exception()
        return jsonify(with_error("알림을 불러오지 못했습니다. 잠시 뒤 다시 해 주세요.")), 500


@login_required
def api_notifications_pending_interrupts():
    """다시 이어지거나 화면으로 돌아왔을 때 띄울 확인창 알림."""
    return _items_to_show(interrupts_to_show)


@login_required
def api_notifications_pending_urgent():
    """다시 이어지거나 화면으로 돌아왔을 때 빨간 창으로 띄울 급한 알림."""
    return _items_to_show(lambda db, user_id: urgent_to_show(db, user_id, current_user()))


NEW_VIEWS = {
    "notifications.api_notifications_list": api_notifications_list,
    "notifications.api_notifications_badge": api_notifications_badge,
    "notifications.api_notifications_pending_interrupts": api_notifications_pending_interrupts,
    "notifications.api_notifications_pending_urgent": api_notifications_pending_urgent,
}
