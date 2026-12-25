"""이 사람의 켜진 기기와 안 읽은 알림 수."""

from __future__ import annotations

from typing import Any, Optional

from foms.areas.alerts.queries.bell import unread_count
from foms.services.notifications.muted_teams import user_id_is_muted
from models import NotificationPushSubscription


def latest_active_subscription(db: Any, user_id: int) -> Optional[NotificationPushSubscription]:
    """가장 나중에 켠 기기. 켜 둔 기기가 없으면 None."""
    return (
        db.query(NotificationPushSubscription)
        .filter(
            NotificationPushSubscription.user_id == user_id,
            NotificationPushSubscription.revoked_at.is_(None),
        )
        .order_by(NotificationPushSubscription.id.desc())
        .first()
    )


def subscription_at(db: Any, endpoint: str) -> Optional[NotificationPushSubscription]:
    """이 받는 주소로 저장해 둔 기기. 없으면 None."""
    return (
        db.query(NotificationPushSubscription)
        .filter(NotificationPushSubscription.endpoint == endpoint)
        .first()
    )


def unread_on_phone(db: Any, user_id: Optional[int]) -> int:
    """휴대폰에 보일 안 읽은 알림 수. 알림을 받지 않는 팀이면 0 이다."""
    if user_id is None or user_id_is_muted(db, user_id):
        return 0
    return unread_count(db, user_id)
