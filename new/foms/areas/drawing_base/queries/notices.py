"""도면 일이 남기는 알림 줄. 커밋은 부르는 쪽이 한다."""

from __future__ import annotations

from typing import Any

from models import Notification


def add_notices(db: Any, rows: list[dict[str, Any]]) -> list[Notification]:
    """알림 줄을 차례대로 더하고 번호까지 받아 돌려준다."""
    notices = [Notification(**fields) for fields in rows]
    for notice in notices:
        db.add(notice)
    db.flush()
    return notices
