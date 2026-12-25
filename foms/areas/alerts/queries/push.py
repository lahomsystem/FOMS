"""이 사람의 켜진 기기와 안 읽은 알림 수."""

from __future__ import annotations

from typing import Any, Optional

from sqlalchemy import func

from foms.services.notifications.muted_teams import user_id_is_muted
from models import NotificationPushSubscription, NotificationUserState


def _latest_active_subscription(db: Any, user_id: int) -> Optional[NotificationPushSubscription]:
    """대상 사용자의 최신 활성(미revoke) 구독 1건(없으면 None)."""
    return (
        db.query(NotificationPushSubscription)
        .filter(
            NotificationPushSubscription.user_id == user_id,
            NotificationPushSubscription.revoked_at.is_(None),
        )
        .order_by(NotificationPushSubscription.id.desc())
        .first()
    )


def _unread_count(db: Any, user_id: Optional[int]) -> int:
    """현재 사용자 미읽음·미보관 알림 수(배지와 동일 기준)."""
    if user_id is None or user_id_is_muted(db, user_id):  # 시공팀은 알림을 받지 않는다(muted_teams)
        return 0
    count = (
        db.query(func.count(NotificationUserState.id))
        .filter(
            NotificationUserState.user_id == user_id,
            NotificationUserState.archived_at.is_(None),
            NotificationUserState.read_at.is_(None),
        )
        .scalar()
    )
    return int(count or 0)
