"""AI 도면팀원 노트의 알림 줄."""

from __future__ import annotations

from sqlalchemy.orm import Session

from models import Notification


def add_note_notice(db: Session, kind: str, title: str, message: str, author: tuple[int, str]) -> Notification:
    """도면팀에 보낼 알림 줄을 만든다. ``author`` 는 보낸 사람의 (번호, 이름)이다. 커밋은 부르는 쪽이 한다."""
    notif = Notification(order_id=None, notification_type=kind, target_team='DRAWING', title=title, message=message,
                         created_by_user_id=author[0], created_by_name=author[1])
    db.add(notif)
    db.flush()
    return notif
