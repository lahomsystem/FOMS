"""알림을 보내는 문.

부르는 쪽이 차례를 지킨다. 알림 줄을 만들고 ``fan_out_new_notification`` 으로 받을 사람을 붙인 뒤 commit 하고,
그다음에 폰 푸시 · 실시간 알림 · 배지 비우기를 부른다. commit 보다 먼저 보내면 아직 없는 알림을 읽으러 간다.
"""

from __future__ import annotations

from foms.core.notify_people import resolve_notification_recipient_user_ids
from foms.core.old_place import look_up_each_time
from foms.services.notifications import badge_cache, push_sender, realtime_notifications, recipients

__all__ = [
    "emit_erp_notification_to_users",
    "enqueue_push_for_notification",
    "fan_out_new_notification",
    "invalidate_badge_cache_for_user_ids",
    "resolve_notification_recipient_user_ids",
]

fan_out_new_notification = look_up_each_time(recipients, recipients.fan_out_new_notification)
enqueue_push_for_notification = look_up_each_time(push_sender, push_sender.enqueue_push_for_notification)
emit_erp_notification_to_users = look_up_each_time(realtime_notifications, realtime_notifications.emit_erp_notification_to_users)
invalidate_badge_cache_for_user_ids = look_up_each_time(badge_cache, badge_cache.invalidate_badge_cache_for_user_ids)
