"""요청 서랍을 견줄 때 쓰는 지어낸 사람 · 주문 · 알림."""

from __future__ import annotations

import itertools
from datetime import date, datetime, timedelta
from types import SimpleNamespace
from typing import Any

from db import db_session
from models import Notification, NotificationUserState, Order
from tests.support.users import create_user

NOW = datetime(2026, 3, 10, 1, 0, 0)
TODAY = date(2026, 3, 10)
#: 알림과 요청의 시각을 세는 첫 자리. 지금보다 이틀 앞이다.
START = NOW - timedelta(days=2)
DAY = 86400
FACTORY, REVISION, CANCELLED = "DRAWING_FACTORY_REQUEST", "DRAWING_REVISION", "DRAWING_REVISION_CANCELLED"
URGENT, REMAKE, AS_ASK, AS_AGAIN = "URGENT_MENTION", "REMAKE_REGISTERED", "AS_DRAWING_REQUEST", "AS_DRAWING_REVISION"
_NUMBERS = itertools.count(1)


def at(sec: float) -> datetime:
    return START + timedelta(seconds=sec)


def text_at(sec: float) -> str:
    return at(sec).strftime("%Y-%m-%d %H:%M:%S")


def person(name: str, team: str | None, role: str = "STAFF", **changed: Any) -> SimpleNamespace:
    made = create_user(f"same-drawer-{next(_NUMBERS)}", name, role=role, team=team, returns="snapshot", **changed)
    return SimpleNamespace(id=made.id, name=name)


def factory(number: str, by: Any, sec: float, **more: Any) -> dict[str, Any]:
    """공장이 도면을 고쳐 달라고 한 요청."""
    return {"id": number, "numbers": [2], "note": f"상판 {number}", "by_user_id": by.id, "by_name": by.name,
            "at": text_at(sec), "state": "open", **more}


def revision(by: Any, sec: float, **more: Any) -> dict[str, Any]:
    """영업이 도면을 고쳐 달라고 한 기록."""
    return {"action": "REQUEST_REVISION", "by_user_id": by.id, "by_user_name": by.name, "at": text_at(sec),
            "note": f"손잡이 {sec}", "files": [], "target_drawing_numbers": [1], **more}


def cancel(by: Any, sec: float, asked: Any, **more: Any) -> dict[str, Any]:
    return {"action": "REVISION_CANCELLED", "at": text_at(sec), "by_user_id": by.id, "by_user_name": by.name,
            "reason": "그대로 하기로 함", "request": asked, **more}


def act(action: str, by: Any, sec: float, **more: Any) -> dict[str, Any]:
    """AS 차수의 이력 한 줄."""
    return {"action": action, "at": at(sec).isoformat(), "by": by.id, "by_name": by.name, "note": "", **more}


def as_round(number: str, status: str, by: Any, sec: float, *acts: dict[str, Any], **more: Any) -> dict[str, Any]:
    return {"round_id": number, "status": status, "opened_at": at(sec).isoformat(), "opened_by": by.id, "opened_by_name": by.name,
            "memo": f"문짝 {number}", "files": [], "history": [act("REQUEST", by, sec), *acts], **more}


def remake(status: str, visit: str = "") -> dict[str, Any]:
    return {"current_cycle_id": "c1", "cycles": [{"cycle_id": "c1", "no": 1, "status": status,
                                                  "visit": {"date": visit} if visit else {}}]}


def order(due_in: int | None = 5, holder: Any = None, *, stage: str = "DRAWING", deleted: bool = False, **pieces: Any) -> int:
    """지어낸 주문. ``due_in`` 은 시공일까지 남은 날이고 None 이면 시공일이 없다."""
    due = None if due_in is None else (TODAY + timedelta(days=due_in)).isoformat()
    row = Order(received_date="2026-03-02", customer_name="CLAUDE-TEST-손님", phone="010-0000-0000", address="지어낸 주소",
                product="붙박이장", status=stage, is_erp_order=True, erp_stage_code=stage, erp_construction_date=due,
                deleted_at=NOW if deleted else None,
                structured_data={"workflow": {"stage": stage}, "assignments": {
                    "drawing_assignee_user_ids": [holder.id] if holder else []}, **pieces})
    db_session.add(row)
    db_session.commit()
    return row.id


def note(kind: str, order_id: int | None, sec: float, by: Any, *to: Any, title: str = "알림", by_name: str | None = None,
         **state: float) -> int:
    """알림 하나와 받는 사람마다 상태 줄 하나. ``state`` 는 ``read_at`` 같은 칸에 넣을 시각(초)이다."""
    row = Notification(order_id=order_id, notification_type=kind, target_type="ORDER" if order_id else "USER", title=title,
                       message=f"글 {kind}", created_by_user_id=getattr(by, "id", None),
                       created_by_name=by_name or getattr(by, "name", None), created_at=at(sec))
    db_session.add(row)
    db_session.flush()
    for who in to:
        mark(row.id, who, **state)
    db_session.commit()
    return row.id


def mark(note_id: int, who: Any, **state: float) -> None:
    """받는 사람의 상태 줄을 더한다."""
    db_session.add(NotificationUserState(notification_id=note_id, user_id=who.id, recipient_source="TEAM",
                                         **{name: at(sec) for name, sec in state.items()}))
    db_session.commit()
