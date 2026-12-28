"""알림 종 배지 숫자 캐시와 알림 기록 한 줄 쓰기 — 알림 API · 알림 여는 길 · 알림 만드는 곳이 함께 쓴다.

원래 ``foms.api.notifications`` 안에 있었으나, 아래 계층(services · web)이 API 를 거꾸로 부르지 않도록 이곳으로 옮겼다.
``foms.api.notifications`` 는 같은 이름으로 다시 내보내므로 기존 호출은 그대로 동작한다.
"""
from __future__ import annotations

from models import NotificationEvent

# 배지 카운트 캐시: user_id -> (count, expiry_unix_ts). DB 부하 감소용.
_badge_cache: dict = {}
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
