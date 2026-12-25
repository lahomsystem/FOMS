"""종 알림 한 줄의 받는 사람 상태를 읽는다."""

from models import NotificationUserState


def _owner_state(db, notification_id, user_id):
    """(notification_id, user_id) owner state row 조회. 없으면 None."""
    return (
        db.query(NotificationUserState)
        .filter(
            NotificationUserState.notification_id == notification_id,
            NotificationUserState.user_id == user_id,
        )
        .first()
    )
