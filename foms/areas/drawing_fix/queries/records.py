"""도면 고치기가 남기는 알림 줄, 주문 이벤트 줄, 감사 기록 줄. 커밋은 부르는 쪽이 한다."""

from __future__ import annotations

from typing import Any

from models import Notification, OrderEvent, SecurityLog


def add_notice(db: Any, **fields: Any) -> Notification:
    """알림 줄 하나를 더하고 번호까지 받아 돌려준다."""
    notice = Notification(**fields)
    db.add(notice)
    db.flush()
    return notice


def new_event(**fields: Any) -> OrderEvent:
    """주문 이벤트 한 줄을 만들기만 한다."""
    return OrderEvent(**fields)


def add_event(db: Any, **fields: Any) -> None:
    """주문 이벤트 한 줄을 더한다."""
    db.add(new_event(**fields))


def add_audit(db: Any, **fields: Any) -> None:
    """감사 기록 한 줄을 더한다."""
    db.add(SecurityLog(**fields))
