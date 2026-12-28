"""알림 주소에 같은 일을 옛 코드와 새 코드로 한 번씩 시키고, 답 · 저장된 줄 · 밖으로 나간 일을 견주는 준비물."""
from __future__ import annotations

import re
import sys
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from typing import Any

import pytest
from sqlalchemy import event

from db import db_session, engine
from foms.platform import area_switch
from foms.platform.new_areas import failures
from foms.services import audit_writer
from foms.services.notifications.badge_cache import _badge_cache
from models import (
    DomainSideEffectOutbox, Notification, NotificationEvent, NotificationPushSubscription, NotificationUserState,
    Order, SecurityLog, User,
)
from tests.conftest import _reset_database_to_fresh, _reset_db_derived_process_caches
from tests.support.session_login import login_user

NOW = datetime(2027, 2, 10, 3, 0, 0)
TODAY = date(2027, 2, 10)
STORED = (Notification, NotificationUserState, NotificationEvent, NotificationPushSubscription, DomainSideEffectOutbox,
          SecurityLog)
#: DB 나 요청이 스스로 채워 돌릴 때마다 달라지는 칸
_CLOCK = {"timestamp", "request_id", "updated_at", "created_at"}
HEADERS = {"X-FOMS-Notification-Write": "1"}


def swap(monkeypatch: pytest.MonkeyPatch, name: str, fake: Any) -> None:
    """옛 모듈과 새 모듈이 들고 있는 이 이름을 모두 같은 가짜로 바꾼다."""
    for module_name, module in list(sys.modules.items()):
        if module is not None and module_name.startswith("foms.") and name in vars(module):
            monkeypatch.setattr(module, name, fake)


class Window:
    """한 사람이 로그인한 창. 물어본 것마다 답과 SQL 차례를 적어 둔다."""

    def __init__(self, app: Any, who: int | None) -> None:
        self.client, self.said = app.test_client(), []
        if who:
            login_user(self.client, db_session.get(User, who))

    def ask(self, path: str, body: Any = None, method: str | None = None, headers: dict | None = None) -> Any:
        """주소에 묻고 (상태 숫자, 답, 새 주소, SQL 차례)를 적는다. 답만 돌려준다."""
        db_session.remove()
        method = method or ("GET" if body is None else "POST")
        with _sql() as ran:
            said = self.client.open(path, method=method, json=body, headers=HEADERS if headers is None else headers)
        content = said.get_json() if said.is_json else said.get_data(as_text=True)
        if isinstance(content, dict) and isinstance(content.get("error"), dict):
            content["error"].pop("request_id", None)
        self.said.append((method, path, said.status_code, content, said.headers.get("Location"), ran))
        return content


@contextmanager
def _sql() -> Iterator[list[str]]:
    ran: list[str] = []

    def cursor(_conn, _cursor, statement, *_rest):
        table = re.search(r"(?:FROM|INTO|UPDATE)\s+(\w+)", statement)
        ran.append(f"{statement.split()[0]} {table[1] if table else ''}")

    def commit(_conn):
        ran.append("COMMIT")

    event.listen(engine, "before_cursor_execute", cursor)
    event.listen(engine, "commit", commit)
    try:
        yield ran
    finally:
        event.remove(engine, "before_cursor_execute", cursor)
        event.remove(engine, "commit", commit)


def stored() -> dict[str, list[dict[str, Any]]]:
    """알림과 그에 딸린 표에 저장된 줄 모두."""
    db_session.remove()
    return {
        model.__name__: [
            {c.key: getattr(row, c.key) for c in model.__mapper__.column_attrs if c.key not in _CLOCK}
            for row in db_session.query(model).order_by(model.id)
        ]
        for model in STORED
    }


def both(app: Any, monkeypatch: pytest.MonkeyPatch, story: Callable[[], Any]) -> Any:
    """``story`` 를 옛 코드와 새 코드로 빈 DB 에서 한 번씩 돌려 견주고, 새 코드의 결과를 돌려준다."""
    assert "alerts" not in failures(app)
    runs = []
    for modes in ({}, {"alerts": "all"}):
        _reset_database_to_fresh()
        _reset_db_derived_process_caches()
        _badge_cache.clear()
        audit_writer._dedupe_cache.clear()
        for limiter in app.extensions["limiter"]:
            limiter.reset()
        with monkeypatch.context() as patch:
            patch.delenv(area_switch.LOCAL_ENV, raising=False)
            patch.setattr(area_switch, "_remembered", area_switch._remembered)  # 끝나면 스위치를 원래대로 돌려놓는다
            area_switch.pretend(modes)
            with app.app_context():
                assert area_switch.uses_new("alerts") is bool(modes)
            sent: list = []
            swap(patch, "now_utc_naive", lambda: NOW)
            swap(patch, "get_today_kst", lambda: TODAY)
            swap(patch, "enqueue_push_for_notification", lambda nid, db=None: sent.append(("푸시", nid)))
            swap(patch, "emit_erp_notification_to_users", lambda ids, payload: _shown(sent, ids, payload))
            swap(patch, "is_list_freelancer", lambda user: user is not None and user.username == "s_free")
            swap(patch, "send_test_push", lambda sub_id: sent.append(("시험", sub_id)) or {"sent": True, "reason": None})
            runs.append({"답": story(), "저장": stored(), "보냄": sent})
    old, new = runs
    for part in old:
        assert new[part] == old[part], f"{part}: {_first_difference(old[part], new[part])}"
    return new


def _shown(sent: list, ids: list[int], payload: dict[str, Any]) -> int:
    """화면으로 보낸 것을 적는다. 제목이 ``일부`` 면 열어 둔 화면이 하나도 없는 셈 친다."""
    sent.append(("화면", ids, payload))
    return 0 if payload["title"] == "일부" else len(ids)


def _first_difference(old: Any, new: Any, where: str = "") -> str:
    """어디부터 다른지 한 줄로."""
    pairs: Any = ()
    if isinstance(old, dict) and isinstance(new, dict) and old.keys() == new.keys():
        pairs = ((key, old[key], new[key]) for key in old)
    elif isinstance(old, (list, tuple)) and isinstance(new, (list, tuple)) and len(old) == len(new):
        pairs = ((at, *pair) for at, pair in enumerate(zip(old, new)))
    for key, before, after in pairs:
        if before != after:
            return _first_difference(before, after, f"{where}/{key}")
    return f"{where} 옛={old!r} 새={new!r}"


def people() -> dict[str, int]:
    """관리자 · 매니저 · 영업 · 프리랜서 · 생산 · 시공팀 · 꺼진 사람을 만든다."""
    rows = {
        "admin": User(username="s_admin", password="x", name="홍길동", role="ADMIN", team="CS"),
        "sales": User(username="s_sales", password="x", name="김철수", role="STAFF", team="SALES"),
        "plant": User(username="s_plant", password="x", name="이영희", role="VIEWER", team="PRODUCTION"),
        "crew": User(username="s_crew", password="x", name="김철수", role="STAFF", team="CONSTRUCTION"),
        "gone": User(username="s_gone", password="x", name="이영희", role="STAFF", team="CS", is_active=False),
        "free": User(username="s_free", password="x", name="홍길동", role="STAFF", team="SALES"),
        "manager": User(username="s_manager", password="x", name="이영희", role="MANAGER", team="DRAWING"),
    }
    db_session.add_all(rows.values())
    db_session.commit()
    return {key: row.id for key, row in rows.items()}


def order(name: str = "홍길동", **columns: Any) -> int:
    """오늘 실측이 있는 주문 하나."""
    row = Order(
        received_date=TODAY, customer_name=name, phone="010-0000-0000", address="서울", product="가구",
        status="ERPORDER", manager_name="김철수", is_erp_order=True,
        structured_data={"workflow": {"stage": "MEASURE"}, "schedule": {"measurement": {"date": TODAY.isoformat(), "time": "10:00"}}},
    )
    for key, value in columns.items():
        setattr(row, key, value)
    db_session.add(row)
    db_session.commit()
    return row.id


def alert(users: list[int], *, minutes: int = 5, state: dict[str, Any] | None = None, **columns: Any) -> int:
    """``users`` 가 함께 받은 알림 하나. ``minutes`` 분 전에 왔다."""
    values = {"notification_type": "ANNOUNCEMENT", "target_type": "TEAM", "title": "알림", "message": "글",
              "created_at": NOW - timedelta(minutes=minutes), **columns}
    row = Notification(**values)
    db_session.add(row)
    db_session.flush()
    db_session.add_all(NotificationUserState(notification_id=row.id, user_id=u, recipient_source="TEAM", **(state or {})) for u in users)
    db_session.commit()
    return row.id
