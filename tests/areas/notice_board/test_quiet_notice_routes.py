"""공지를 쓰고 고치고 지우고 확인하다가 DB 가 실패하거나 적은 것이 틀렸을 때, 그리고 협력사 직원이 직원 공지 주소에 들어올 때의 갈래.

실패 기록을 한 줄 더 남기는 것은 새 코드가 일부러 더한 것이라 답과 저장 차례만 견준다.
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from flask import g
from sqlalchemy.exc import SQLAlchemyError

from foms.api import notices as old
from foms.areas.notice_board.routes import admin_api as new_admin
from foms.areas.notice_board.routes import api as new_api
from foms.areas.notice_board.routes import pages as new_pages
from foms.web import notices as old_pages

USER = SimpleNamespace(id=1, username="hong", name="홍길동", role="ADMIN", team="CS", partner_org_id=None, is_active=True)


def _broken(*args, **kwargs):
    raise SQLAlchemyError("DB 실패")


def _run(app, monkeypatch, home, view, service, args, failing=_broken):
    steps = []
    db = SimpleNamespace(commit=lambda: steps.append("commit"), rollback=lambda: steps.append("rollback"))
    monkeypatch.setattr(home, "get_db", lambda: db)
    monkeypatch.setattr(home, service, failing)
    with app.test_request_context("/notices", method="POST", json={"title": "안내"}):
        g.current_user = USER
        response = app.make_response(getattr(home, view)(*args))
        return response.status_code, response.get_json(), steps


@pytest.mark.parametrize("home, view, service, args", [
    (new_admin, "api_create_notice", "create_notice", ()),
    (new_admin, "api_update_notice", "update_notice", (3,)),
    (new_admin, "api_delete_notice", "delete_notice", (3,)),
    (new_api, "ack_notice", "svc_ack_notice", (3,)),
    (new_api, "read_notice", "mark_read", (3,))])
def test_database_failure(app, monkeypatch, home, view, service, args):
    before = _run(app, monkeypatch, old, view, service, args)
    after = _run(app, monkeypatch, home, view, service, args)
    assert after == before
    assert before[0] == 500 and before[2] == ["rollback"]


@pytest.mark.parametrize("view, service, args", [
    ("api_create_notice", "create_notice", ()), ("api_update_notice", "update_notice", (3,))])
def test_wrong_input(app, monkeypatch, view, service, args):
    def run(home):
        def refuse(*_args, **_kwargs):
            raise home.NoticeInputError("없는 팀이 들어 있습니다.")

        return _run(app, monkeypatch, home, view, service, args, refuse)

    before = run(old)
    assert run(new_admin) == before
    assert before[0] == 400 and before[2] == ["rollback"]


def test_partner_is_sent_to_own_list(app, monkeypatch):
    def run(home):
        with app.test_request_context("/notices"):
            g.current_user = SimpleNamespace(partner_org_id=5)
            response = app.make_response(home.notice_list.__wrapped__())
            return response.status_code, response.headers["Location"]

    assert run(new_pages) == run(old_pages)
