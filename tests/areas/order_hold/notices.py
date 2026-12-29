"""보류 알림 시험이 함께 쓰는 사람들과, 간 알림을 읽는 법."""

from __future__ import annotations

from typing import Any, NamedTuple

from db import db_session
from models import Notification, NotificationUserState, User
from tests.support.users import create_user

TEAMS = {"cs2": "CS", "seller": "SALES", "drawer": "DRAWING", "shipper": "SHIPMENT", "maker": "PRODUCTION"}


class Told(NamedTuple):
    """간 알림 한 줄. ``to`` 는 받은 사람들의 아이디다."""

    kind: str
    to: set[str]
    title: str
    text: str


def add_people() -> None:
    """팀마다 한 사람과 생산 반장."""
    for username, team in TEAMS.items():
        part = "cut" if team == "PRODUCTION" else None
        create_user(username, f"가짜{username}", team=team, hash_password=False, production_part=part)
    create_user("lead", "가짜반장", team="PRODUCTION", hash_password=False, production_lead=True)


def told() -> list[Told]:
    """지금까지 간 알림. 먼저 간 것부터다."""
    db_session.expire_all()
    rows = db_session.query(Notification).order_by(Notification.id).all()
    return [Told(row.notification_type, _receivers(row.id), row.title, row.message or "") for row in rows]


def _receivers(notification_id: int) -> set[str]:
    rows = db_session.query(User.username).join(NotificationUserState, NotificationUserState.user_id == User.id)
    return {username for (username,) in rows.filter(NotificationUserState.notification_id == notification_id)}


def forget() -> None:
    """지금까지 간 알림을 지운다."""
    for model in (NotificationUserState, Notification):
        db_session.query(model).delete()
    db_session.commit()


def dead(*_: Any, **__: Any) -> None:
    raise RuntimeError("알림 서버가 죽었습니다")
