"""알림을 보내는 문.

부르는 쪽이 차례를 지킨다. 알림 줄을 만들고 ``fan_out_new_notification`` 으로 받을 사람을 붙인 뒤 commit 하고,
그다음에 폰 푸시 · 실시간 알림 · 배지 비우기를 부른다. commit 보다 먼저 보내면 아직 없는 알림을 읽으러 간다.
"""

from __future__ import annotations

from foms.core.notify_people import resolve_notification_recipient_user_ids
from foms.services.notifications.badge_cache import invalidate_badge_cache_for_user_ids
from foms.services.notifications.push_sender import enqueue_push_for_notification
from foms.services.notifications.realtime_notifications import emit_erp_notification_to_users
from foms.services.notifications.recipients import fan_out_new_notification

__all__ = [
    "emit_erp_notification_to_users",
    "enqueue_push_for_notification",
    "fan_out_new_notification",
    "invalidate_badge_cache_for_user_ids",
    "resolve_notification_recipient_user_ids",
]
