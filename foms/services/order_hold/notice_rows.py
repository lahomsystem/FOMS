"""보류 알림 줄을 만들고 받을 사람을 붙인다."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any, Optional

from foms.core.notify import fan_out_new_notification
from foms.services.order_hold.notice_text import Words
from models import Notification, Order, User


def new_row(order: Order, words: Words, actor: Optional[User] = None, **target: Any) -> Notification:
    """알림 한 줄. ``target`` 에는 받을 팀이나 사람을 적는다."""
    by = "FOMS" if actor is None else f"{actor.name} (협력사)" if actor.role == "PARTNER" else actor.name
    return Notification(order_id=order.id, notification_type=words.kind, title=words.title, message=words.message,
                        created_by_user_id=actor.id if actor else None, created_by_name=by, is_read=False, **target)


def add_rows(db: Any, rows: Iterable[Notification], actor_id: Optional[int] = None) -> dict[int, list[int]]:
    """알림 줄을 더하고 받을 사람을 붙인다. 알림 번호마다 받는 사람 번호를 돌려준다. 저장(commit)은 부르는 쪽이 한다."""
    people: dict[int, list[int]] = {}
    for row in rows:
        db.add(row)
        db.flush()
        people[row.id] = [state.user_id for state in fan_out_new_notification(db, row, actor_user_id=actor_id)]
    return people
