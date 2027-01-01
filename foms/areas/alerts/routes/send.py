"""관리자가 알림을 직접 보내는 주소."""

from __future__ import annotations

from typing import Any

from flask import request, session

from foms.areas.alerts.routes.answers import Answer, send_and_answer, with_message
from foms.areas.alerts.routes.guard import notification_write_guard
from foms.areas.alerts.service.send import send_announcement
from foms.core.auth import current_user, login_required


@login_required
@notification_write_guard
def api_notifications_send():
    """관리자와 매니저가 모두 · 팀 · 고른 사람에게 알림을 보낸다."""
    return send_and_answer(_send, "알림을 보내지 못했습니다. 잠시 뒤 다시 해 주세요.")


def _send(db: Any) -> Answer:
    user = current_user()
    if not user or user.role not in ("ADMIN", "MANAGER"):
        return with_message("권한이 없습니다."), 403
    return send_announcement(db, user, session.get("user_id"), request.get_json(silent=True) or {})


NEW_VIEWS = {"notifications.api_notifications_send": api_notifications_send}
