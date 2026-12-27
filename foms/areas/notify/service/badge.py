"""안 읽은 알림 수를 잠깐 기억해 두고, 바뀌면 지운다."""

from __future__ import annotations

# 읽는 화면과 지우는 쪽이 같은 그릇을 봐야 하므로, 옛 코드가 남아 있는 동안은 옛 그릇을 함께 쓴다.
from foms.services.notifications.badge_cache import _badge_cache
from models import NotificationEvent

BADGE_CACHE_TTL_SECONDS = 30


def _invalidate_badge_cache(user_id):
    """사용자별 배지 캐시 무효화 (읽음 처리 시 호출)."""
    if user_id is not None:
        _badge_cache.pop(user_id, None)


def invalidate_badge_cache_for_user_ids(user_ids):
    """여러 사용자의 배지 캐시를 한 번에 무효화."""
    if not user_ids:
        return
    for uid in user_ids:
        try:
            _invalidate_badge_cache(int(uid))
        except (TypeError, ValueError):
            continue


def record_event(
    db, notification_id, event_type, *,
    user_state_id=None, actor_user_id=None, recipient_user_id=None, metadata=None,
):
    """append-only `notification_events` 감사 로그 1건 추가(flush 는 호출자 책임)."""
    db.add(NotificationEvent(
        notification_id=notification_id,
        user_state_id=user_state_id,
        actor_user_id=actor_user_id,
        recipient_user_id=recipient_user_id,
        event_type=event_type,
        metadata_json=metadata,
    ))
