"""요청 서랍의 같은 요청을 옛 함수와 새 함수에 보내 드러난 것을 모두 견준다."""

from __future__ import annotations

import json
import logging
import re
from collections.abc import Callable
from typing import Any

from flask import make_response
from sqlalchemy import event
from sqlalchemy.orm import Session

import foms.api.drawing.request_drawer as old_routes
import foms.areas.drawing_workbench.queries.request_drawer as new_queries
import foms.areas.drawing_workbench.routes.request_drawer as new_routes
import foms.areas.drawing_workbench.service.request_drawer as new_rules
import foms.services.drawing.request_drawer as old_rules
from db import Base, db_session
from models import User
from tests.areas.drawing_workbench.drawer_world import NOW, TODAY
from tests.support.session_login import login_user

URL = "/erp/api/drawing-workbench/request-drawer"
WRITE = {"X-FOMS-Notification-Write": "1"}
VIEWS = {"GET": "api_request_drawer", "POST": "api_request_drawer_dismiss"}
REQUEST_ID = re.compile(r'(?<="request_id":)\s*"[0-9a-f]+"')
#: 부를 때마다 달라지는 것이라 견주지 않는 머리글.
CHANGING_HEADERS = ("Set-Cookie", "Date", "X-Request-ID", "Server-Timing", "X-FOMS-REQ-DIAG")


#: SQL 값과 표에 적힌 시각. 첫 묶음은 ``datetime(2026, 3, 10, …)`` 꼴, 둘째 묶음은 글자 꼴의 해와 달이다.
WHEN = re.compile(r"datetime\.datetime\((\d+, \d+), [^)]*\)|(\d{4}-\d\d)-\d\d[T ]\d\d:\d\d:\d\d(?:\.\d+)?")
#: 시험이 정한 시각의 달.
OURS = (f"{NOW.year}, {NOW.month}", f"{NOW.year}-{NOW.month:02d}")


def _calm(value: Any) -> str:
    """시험이 정한 달의 시각은 두고, 부를 때마다 달라지는 진짜 시각만 가린다."""
    return WHEN.sub(lambda found: found[0] if (found[1] or found[2]) in OURS else "<때>", repr(value))


class DrawerSides:
    """답 · SQL · 커밋 · 모든 표 · 종 숫자를 다시 세게 한 사람 · 기록을 견준다."""

    def __init__(self, client: Any, monkeypatch: Any, caplog: Any) -> None:
        self.client, self.patch, self.caplog = client, monkeypatch, caplog
        caplog.set_level(logging.INFO)
        for module in (old_rules, new_rules, new_queries):
            monkeypatch.setattr(module, "now_utc_naive", lambda: NOW)
        for module in (old_rules, new_rules):
            monkeypatch.setattr(module, "get_today_kst", lambda: TODAY)
        self.counted: list[Any] = []
        for module in (old_routes, new_routes):
            monkeypatch.setattr(module, "invalidate_badge_cache_for_user_ids", self.counted.append)

    def get(self, who: Any, status: int = 200) -> Any:
        """서랍을 연다. 답의 ``data`` 를 준다."""
        return self._ask("GET", URL, who, status)["said"]["data"] if status == 200 else self._ask("GET", URL, who, status)

    def rows(self, who: Any) -> dict[int, dict[str, Any]]:
        """서랍의 줄을 알림 번호로 찾게 준다."""
        return {row["id"]: row for row in self.get(who)["items"]}

    def dismiss(self, who: Any, body: Any, status: int = 200, headers: Any = None) -> dict[str, Any]:
        """[확인]을 누른다. 새 함수가 남긴 것을 준다."""
        return self._ask("POST", f"{URL}/dismiss", who, status, json=body, headers=WRITE if headers is None else headers)

    def _ask(self, method: str, url: str, who: Any, status: int, **sent: Any) -> dict[str, Any]:
        if who is not None:
            login_user(self.client, db_session.get(User, who.id))
        db_session.commit()
        raw = db_session.connection().connection.driver_connection
        db_session.commit()
        before, found = raw.serialize(), []
        # 첫 번째는 처음 부를 때만 하는 일(캐시 채우기)을 미리 시켜 두는 것이라 견주지 않는다.
        for code in (old_routes, old_routes, new_routes):
            db_session.remove()
            raw.deserialize(before)
            found.append(self._once(code, method, lambda: self.client.open(url, method=method, **sent)))
        for key, was in found[1].items():
            assert found[2][key] == was, key
        assert found[2]["status"] == status
        return found[2]

    def _once(self, code: Any, method: str, send: Callable[[], Any]) -> dict[str, Any]:
        seen: dict[str, Any] = {"steps": [], "given": None}

        def view() -> Any:
            given = make_response(getattr(code, VIEWS[method])())
            seen["given"] = (given.status_code, given.get_data(as_text=True), list(given.headers))
            return given

        self.patch.setitem(self.client.application.view_functions, f"drawing_request_drawer.{VIEWS[method]}", view)
        self.counted.clear()
        self.caplog.clear()
        answer = _watch(send, seen["steps"])
        body = REQUEST_ID.sub('"<요청 번호>"', answer.get_data(as_text=True))
        db_session.remove()
        seen.update(status=answer.status_code, body=body, counted=list(self.counted),
                    said=json.loads(body) if answer.is_json else None, saved=_tables(),
                    headers=[pair for pair in answer.headers if pair[0] not in CHANGING_HEADERS],
                    logs=[(r.levelname, r.getMessage()) for r in self.caplog.records if "drawing" in r.name])
        return seen


def _watch(call: Callable[[], Any], steps: list[Any]) -> Any:
    """부르는 동안의 SQL · 커밋 · 되돌리기를 차례대로 적는다."""
    listeners = [
        (db_session.get_bind(), "before_cursor_execute", lambda _c, _u, sql, values, *_: steps.append((sql, _calm(values)))),
        (Session, "after_commit", lambda _s: steps.append("커밋")),
        (Session, "after_rollback", lambda _s: steps.append("되돌림")),
    ]
    for listener in listeners:
        event.listen(*listener)
    try:
        return call()
    finally:
        for listener in listeners:
            event.remove(*listener)


def _tables() -> dict[str, str]:
    """줄이 하나라도 있는 모든 표의 지금 값."""
    found = {table.name: [dict(row) for row in db_session.execute(table.select()).mappings()]
             for table in Base.metadata.sorted_tables}
    db_session.remove()
    return {name: _calm(rows) for name, rows in found.items() if rows}


def sql_count(seen: dict[str, Any], word: str) -> int:
    """부른 SQL 가운데 ``word`` 가 든 것의 수."""
    return sum(1 for step in seen["steps"] if isinstance(step, tuple) and word in step[0])
