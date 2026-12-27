"""알림 글 속 상담 주소를 읽는다."""

from __future__ import annotations

import re
from typing import Any, Optional

_DESK_LINE = re.compile(
    r"^\[상담\] (https://desk\.channel\.io/#/channels/[A-Za-z0-9_-]{1,64}/user_chats/[A-Za-z0-9_-]{1,64})$", re.M)


def desk_link_from_message(message: Any) -> Optional[str]:
    """알림 글 속 채널톡 상담 주소 — 꼴이 아니면 ``None``."""
    found = _DESK_LINE.search(str(message or ""))
    return found.group(1) if found else None
