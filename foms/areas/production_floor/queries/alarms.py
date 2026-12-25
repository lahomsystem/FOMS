"""alarms.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

import datetime
from typing import Any

from foms.areas.production_base.service import floor_alarm
from foms.areas.production_base.service.floor_alarm_text import (
    LIKE_ESCAPE,
    LIKE_PATTERN,
)
from foms.areas.production_floor.schemas.alarms import (
    NOTICE_LIMIT,
    NOTICE_WINDOW,
    URGENT_LIMIT,
    URGENT_WINDOW,
)
from models import Notification, NotificationUserState


def pending_for(db: Any, user_id: int, now: datetime.datetime) -> dict[str, list[dict[str, Any]]]:
    """그 계정의 안 누른 생산 알람 — 긴급(72시간 · 5건) · 띠(12시간 · 5건), 오래된 것부터. 쿼리 1."""
    rows = (db.query(Notification)
            .join(NotificationUserState, NotificationUserState.notification_id == Notification.id)
            .filter(NotificationUserState.user_id == user_id, NotificationUserState.ack_at.is_(None),
                    NotificationUserState.archived_at.is_(None), Notification.created_at >= now - URGENT_WINDOW,
                    Notification.notification_type.like(LIKE_PATTERN, escape=LIKE_ESCAPE))
            .order_by(Notification.created_at.asc(), Notification.id.asc()).all())
    urgent = [floor_alarm.payload(n) for n in rows if n.is_urgent]
    notices = [floor_alarm.payload(n) for n in rows if not n.is_urgent and n.created_at >= now - NOTICE_WINDOW]
    return {"urgent": urgent[:URGENT_LIMIT], "notices": notices[:NOTICE_LIMIT]}
