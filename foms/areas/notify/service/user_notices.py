"""받을 사람을 한 명씩 정해 둔 알림을 저장한다."""

from __future__ import annotations

from sqlalchemy.orm import Session

from models import (
    Notification,
    NotificationEvent,
    NotificationEventType,
    NotificationRecipientSource,
    NotificationUserState,
)


def save_user_notices(db: Session, notes: list[Notification]) -> None:
    """사람마다 만든 알림에 읽음 상태와 만든 기록을 붙여 저장한다. 커밋은 부른 쪽이 한다."""
    db.add_all(notes)
    db.flush()
    states = [NotificationUserState(
        notification_id=note.id, user_id=note.target_user_id,
        recipient_source=NotificationRecipientSource.TARGET_USER,
    ) for note in notes]
    db.add_all(states)
    db.flush()
    db.add_all(NotificationEvent(
        notification_id=state.notification_id, user_state_id=state.id,
        recipient_user_id=state.user_id, event_type=NotificationEventType.CREATED,
    ) for state in states)
