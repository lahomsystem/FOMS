"""다른 구역이 가져다 쓰는 알림의 규칙과 값. 구역 밖에서는 `service` 만 부를 수 있어 여기 모아 둔다."""

from foms.areas.notify.queries.choices import users_who_turned_off
from foms.areas.notify.queries.muted import is_notification_muted, user_id_is_muted
from foms.areas.notify.queries.recipients import INTERNAL_USERS_ONLY
from foms.areas.notify.schemas.choices import item_key_for_type, read_off
from foms.areas.notify.schemas.facts import safe_facts
from foms.areas.notify.schemas.link_urls import DASHBOARD_URL, is_same_site_path
from foms.areas.notify.schemas.notice_push import FOMS_NOTICE_TYPE
from foms.areas.notify.schemas.open_path import mark_alert_entry

__all__ = [
    "DASHBOARD_URL", "FOMS_NOTICE_TYPE", "INTERNAL_USERS_ONLY", "is_notification_muted", "is_same_site_path",
    "item_key_for_type", "mark_alert_entry", "read_off", "safe_facts", "user_id_is_muted", "users_who_turned_off",
]
