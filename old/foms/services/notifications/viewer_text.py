"""종 목록에서 받는 사람에 맞춰 바꾸는 알림 글.

저장된 글은 모두가 함께 쓰고 폰 알림에도 그대로 나가므로, 사람마다 달라야 하는 말만 목록을 낼 때 붙이고 뗀다.
그래서 이미 쌓인 옛 알림도 같은 글로 보인다.
"""
from __future__ import annotations

import re
from typing import Any

from foms.services.notifications.link_target import can_open_trash

PARTNER_ORDER_DELETED = "PARTNER_ORDER_DELETED"
TRASH_HINT = "휴지통에서 되살릴 수 있습니다."
_TRASH_TAIL = re.compile(r"\s*—\s*" + re.escape(TRASH_HINT) + r"\s*$")


def viewer_message(notification: Any, recipient: Any) -> str | None:
    """``recipient`` 의 종 목록에 보일 본문. 휴지통 안내는 휴지통을 열 수 있는 사람에게만 붙인다."""
    message = getattr(notification, "message", None)
    if not message or getattr(notification, "notification_type", None) != PARTNER_ORDER_DELETED:
        return message
    text = _TRASH_TAIL.sub("", message)
    return f"{text} — {TRASH_HINT}" if can_open_trash(recipient) else text
