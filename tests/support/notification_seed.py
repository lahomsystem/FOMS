"""알림 시험용 사용자 만들기 — 알림 시험 여러 파일에 똑같이 복사돼 있던 준비 함수."""

from __future__ import annotations

from db import db_session
from models import Notification, User


def mk_user(username, name, role="VIEWER", team=None, is_active=True):
    """사용자를 만들어 flush 만 하고 돌려준다(commit 하지 않는다)."""
    user = User(
        username=username,
        password="x",
        name=name,
        team=team,
        role=role,
        is_active=is_active,
    )
    db_session.add(user)
    db_session.flush()
    return user


def mk_notification(**kwargs):
    """공지 알림 1건(기본값 위에 ``kwargs`` 를 덮어 쓴다)을 flush 만 하고 돌려준다."""
    defaults = dict(notification_type="ANNOUNCEMENT", target_type="ORDER", title="t")
    defaults.update(kwargs)
    notif = Notification(**defaults)
    db_session.add(notif)
    db_session.flush()
    return notif
