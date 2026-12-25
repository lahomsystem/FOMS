"""FOMS 안 알림 한 줄 만들기 — 팀에 묻기와 문장으로 고치기가 함께 쓴다."""

from __future__ import annotations

from typing import Any

from foms.core.notify import fan_out_new_notification
from models import Notification


def notify_person(session: Any, kind: str, to_user_id: int, *, title: str, message: str, sender: Any) -> int:
    """직원 한 사람에게 알림 한 줄을 만들어 붙이고 그 번호를 준다. 커밋과 폰 보내기는 부르는 쪽이 한다."""
    note = Notification(notification_type=kind, target_type="USER", target_user_id=to_user_id, order_id=None,
                        is_urgent=False, title=title, message=message, created_by_user_id=int(sender.id),
                        created_by_name=getattr(sender, "name", None), is_read=False)
    session.add(note)
    session.flush()
    fan_out_new_notification(session, note, actor_user_id=int(sender.id))
    return int(note.id)
