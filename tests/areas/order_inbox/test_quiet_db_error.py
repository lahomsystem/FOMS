"""승인 대기 주소에서 DB 오류가 나면 옛 코드와 새 코드가 똑같이 되감고 500 으로 답하는지 본다.

기록 줄은 다르다. 새 코드는 까닭을 찾을 수 있게 오류 흐름까지 실어 오류 높이로 남긴다.
"""

from __future__ import annotations

import logging
from typing import Any

import pytest
from flask import Flask, g
from sqlalchemy.exc import SQLAlchemyError

from db import db_session
from foms.api import erp_actions as old
from foms.areas.order_inbox.routes import api as new
from models import User
from tests.support.graft_switches import switches  # noqa: F401


def _broken(*_args: Any, **_kwargs: Any) -> None:
    raise SQLAlchemyError("가짜 DB 오류")


def _write(module: Any) -> Any:
    return module._write(_broken)


def _inbox(module: Any) -> Any:
    return module.erp_actions_inbox()


def _run(app: Flask, monkeypatch: pytest.MonkeyPatch, module: Any, ask: Any, user: User) -> tuple[Any, int, int]:
    rolled: list[str] = []
    db = db_session()
    with monkeypatch.context() as patch, app.test_request_context("/api/erp-actions/inbox"):
        patch.setattr(module, "reconcile", _broken)
        patch.setattr(db, "rollback", lambda: rolled.append("되감음"))
        patch.setattr(module, "get_db", lambda: db)
        g.current_user = user
        response, status = ask(module)
        return response.get_json(), status, len(rolled)


@pytest.mark.parametrize("ask", [_write, _inbox])
def test_db_error(app: Flask, switches: pytest.MonkeyPatch, monkeypatch: pytest.MonkeyPatch,  # noqa: F811
                  caplog: pytest.LogCaptureFixture, ask: Any) -> None:
    user = User(username="quiet_inbox", password="x", name="홍길동", role="ADMIN", team="CS", is_active=True)
    db_session.add(user)
    db_session.commit()
    was = _run(app, monkeypatch, old, ask, user)
    with caplog.at_level(logging.ERROR):
        now = _run(app, monkeypatch, new, ask, user)
    assert now == was
    assert now[1] == 500 and now[0]["success"] is False and now[2] == 1
    assert any(record.exc_info for record in caplog.records)
