"""주소 하나를 옛 함수와 새 함수로 부르고 겉으로 드러난 것을 모두 견주는 도우미."""

from __future__ import annotations

import itertools
import json
import logging
import re
import uuid
from collections.abc import Callable
from typing import Any

from flask import make_response

from db import db_session
from foms.api.drawing import wizard as old
from tests.areas.drawing_wizard import world
from tests.areas.drawing_wizard.test_same_state import CHANGING_HEADERS, OLD_ENDPOINT, _calm, _watch
from tests.support.session_login import login_user

LOGGERS = ("foms.api.drawing.wizard", "foms.services.image_margin_trim", "foms.areas.drawing_wizard")
#: 새 코드가 오류의 자취를 덧붙여 남기는 기록. 글과 수준은 옛것과 같다.
MORE_DETAIL = "delete failed ("


class Asker:
    """같은 요청을 옛 함수와 새 함수에 보내 답 · SQL · 저장소에 한 일 · 모든 표 · 기록을 견준다."""

    def __init__(self, client: Any, monkeypatch: Any, caplog: Any, new: Any) -> None:
        self.client, self.patch, self.caplog, self.new = client, monkeypatch, caplog, new
        self.before: list[Callable[[], None]] = []
        self.seen: dict[str, Any] = {}
        #: 견주지 않을 SQL. 새 저장 층은 설정 표를 공용 문으로 읽고 써서 그 표의 SQL 만 옛것과 다르다.
        self.skip: Callable[[list[Any]], list[Any]] = lambda steps: steps
        caplog.set_level(logging.INFO)

    def note(self, what: Any) -> None:
        """SQL 과 커밋 사이에 저장소에 한 일 같은 것을 끼워 적는다."""
        self.seen["steps"].append(what)

    def _once(self, code: Any, name: str, send: Callable[[], Any]) -> dict[str, Any]:
        self.seen = seen = {}
        numbers = itertools.count(1)
        self.patch.setattr(uuid, "uuid4", lambda: uuid.UUID(int=next(numbers)))

        def view(**kwargs: Any) -> Any:
            # 500 답의 글은 앱이 나가기 직전에 다른 글로 바꾸므로, 함수가 준 답을 여기서 적어 둔다.
            given = make_response(getattr(code, name)(**kwargs))
            seen["given"] = (given.status_code, given.get_data().hex(), list(given.headers))
            return given

        self.patch.setitem(self.client.application.view_functions, f"{OLD_ENDPOINT}.{name}", view)
        for prepare in self.before:
            prepare()
        self.caplog.clear()
        db_session.remove()
        answer = _watch(send, seen)
        db_session.remove()
        found = [r for r in self.caplog.records if r.name.startswith(LOGGERS)]
        # 오류 글에 든 메모리 자리는 부를 때마다 다르다.
        seen["logs"] = [(r.levelname, r.getMessage(),
                         MORE_DETAIL in r.getMessage() or re.sub(r"0x[0-9a-fA-F]+", "", repr((r.exc_info or [None] * 2)[1])))
                        for r in found]
        seen.update(status=answer.status_code, body=answer.get_data(),
                    headers=[pair for pair in answer.headers if pair[0] not in CHANGING_HEADERS],
                    saved={table: _calm(rows) for table, rows in world.saved().items()})
        self.traced = [bool(r.exc_info) for r in found]
        return seen

    def __call__(self, name: str, method: str, url: str, who: Any, **kwargs: Any) -> tuple[int, dict[str, Any]]:
        """``(상태 번호, 새 함수가 남긴 것)``. ``data`` 가 함수면 부를 때마다 새로 만든다."""
        if who is not None:
            login_user(self.client, who if hasattr(who, "id") else world.person(role=who[0], team=who[1]))
        db_session.commit()
        raw = db_session.connection().connection.driver_connection
        db_session.commit()
        before = raw.serialize()
        make = kwargs.pop("data", None)
        found = []
        # 첫 번째는 처음 부를 때만 하는 일(캐시 채우기)을 미리 시켜 두는 것이라 견주지 않는다.
        for code in (old, old, self.new):
            db_session.remove()
            raw.deserialize(before)
            sent = {} if make is None else {"data": make() if callable(make) else make}
            found.append(self._once(code, name, lambda sent=sent: self.client.open(url, method=method, **sent, **kwargs)))
        for seen in found:
            # 바이트 칸은 메모리 자리로 적혀 부를 때마다 다르다. 담긴 내용은 표를 견줄 때 본다.
            seen["steps"] = [(step[0], re.sub(r"0x[0-9a-fA-F]+", "", step[1])) if "<memory at" in str(step)
                             else step for step in self.skip(seen["steps"])]
        for key, was in found[1].items():
            assert found[2][key] == was, key
        return found[2]["status"], found[2]


class Broken:
    """이름을 댄 일만 넘어지는 세션."""

    def __init__(self, *names: str) -> None:
        self._names = names

    def __getattr__(self, name: str) -> Any:
        if name not in self._names:
            return getattr(db_session, name)

        def fail(*_args: Any, **_more: Any) -> None:
            raise RuntimeError(f"{name} 멎음")

        return fail


def without_settings(steps: list[Any]) -> list[Any]:
    """설정 표를 읽고 쓰는 SQL 과 그때 쓰는 저장 지점을 뺀다. 저장 지점을 닫을 때 나는 커밋 알림도 뺀다."""
    kept: list[Any] = []
    for step in steps:
        if step == "커밋" and kept and kept[-1] == "저장 지점 닫음":
            kept.pop()
            continue
        sql = step[0] if isinstance(step, tuple) else ""
        if sql.startswith("RELEASE SAVEPOINT"):
            kept.append("저장 지점 닫음")
        elif not sql.startswith("SAVEPOINT") and "system_settings" not in sql:
            kept.append(step)
    return kept


def said(seen: dict[str, Any]) -> Any:
    """함수가 준 답을 푼다."""
    return json.loads(bytes.fromhex(seen["given"][1]))


def rows(seen: dict[str, Any], table: str) -> list[dict[str, Any]]:
    """부른 뒤 그 표에 있는 줄."""
    return json.loads(seen["saved"].get(table, "[]"))
