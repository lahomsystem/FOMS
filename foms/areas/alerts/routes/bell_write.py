"""종 알림을 읽음 · 보관 · 확인으로 바꾸는 주소."""

from __future__ import annotations

from flask import session

from foms.areas.alerts.routes.answers import save_and_answer, with_message
from foms.areas.alerts.routes.guard import notification_write_guard
from foms.areas.alerts.service.bell_marks import ACK, ARCHIVE, READ, mark_all, mark_one
from foms.core.auth import login_required

_READ_FAILED = with_message("알림을 읽음 처리하지 못했습니다. 잠시 뒤 다시 해 주세요.")
_ARCHIVE_FAILED = with_message("알림을 보관하지 못했습니다. 잠시 뒤 다시 해 주세요.")
_ACK_FAILED = with_message("긴급 알림 확인을 저장하지 못했습니다. 잠시 뒤 다시 해 주세요.")


@login_required
@notification_write_guard
def api_notification_mark_read(notification_id):
    """내 알림 하나를 읽음으로 바꾼다."""
    return save_and_answer(lambda db: mark_one(db, notification_id, session.get("user_id"), READ), _READ_FAILED)


@login_required
@notification_write_guard
def api_notifications_mark_all_read():
    """보관하지 않은 내 알림을 모두 읽음으로 바꾼다."""
    return save_and_answer(lambda db: mark_all(db, session.get("user_id"), READ), _READ_FAILED)


@login_required
@notification_write_guard
def api_notification_archive(notification_id):
    """내 알림 하나를 보관해 목록에서 뺀다."""
    return save_and_answer(lambda db: mark_one(db, notification_id, session.get("user_id"), ARCHIVE), _ARCHIVE_FAILED)


@login_required
@notification_write_guard
def api_notifications_archive_all():
    """내 알림을 모두 보관해 목록에서 뺀다."""
    return save_and_answer(lambda db: mark_all(db, session.get("user_id"), ARCHIVE), _ARCHIVE_FAILED)


@login_required
@notification_write_guard
def api_notification_ack(notification_id):
    """급한 알림을 확인했다고 적는다. 읽음과는 따로다."""
    return save_and_answer(lambda db: mark_one(db, notification_id, session.get("user_id"), ACK), _ACK_FAILED)


NEW_VIEWS = {
    "notifications.api_notification_mark_read": api_notification_mark_read,
    "notifications.api_notifications_mark_all_read": api_notifications_mark_all_read,
    "notifications.api_notification_archive": api_notification_archive,
    "notifications.api_notifications_archive_all": api_notifications_archive_all,
    "notifications.api_notification_ack": api_notification_ack,
}
