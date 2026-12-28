"""설정 줄을 처음 만드는 순간이 겹쳤을 때도 화면은 옛것과 같은 '저장하지 못했습니다'(500)를 받는다."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from sqlalchemy.exc import IntegrityError

from foms.areas.ai_staff.routes import api as staff
from foms.areas.assistant.routes import fix_api, panel_api
from foms.core.settings import SettingConflictError

STAFF_WRITES = (("ai_staff_levels", "save_levels"), ("ai_staff_evals_settings", "save_eval_settings"),
                ("ai_staff_evals_run", "begin_run"), ("ai_staff_evals_fix_set", "fix_set"),
                ("ai_staff_evals_mark_save", "save_mark"), ("ai_staff_evals_grow_save", "grow_act"))
PANEL_WRITES = (("cs_agent_switch_loop", "change_loop", {"on": False}),
                ("cs_agent_switch_draft", "change_draft_mode", {"mode": "off"}),
                ("cs_agent_calculator_check", "confirm", {}))
CLASHES = (SettingConflictError(1), IntegrityError("설정 줄", {}, Exception("겹침")))


class _Session:
    """되돌린 횟수만 세는 가짜 DB."""

    def __init__(self) -> None:
        self.rolled_back = 0

    def rollback(self) -> None:
        self.rolled_back += 1


def _answer(app, monkeypatch, module, view: str, writer: str, body: dict, clash: Exception) -> tuple:
    session = _Session()

    def refuse(*_args, **_kwargs):
        raise clash

    monkeypatch.setattr(module, "get_db", lambda: session)
    monkeypatch.setattr(module, writer, refuse)
    with app.test_request_context(json=body, method="POST"):
        reply, status = getattr(module, view)(*(["p1"] if view == "cs_agent_fix_decide" else []))
        return status, reply.get_json()["success"], session.rolled_back


@pytest.mark.parametrize("clash", CLASHES, ids=("먼저 만듦", "겹친 줄"))
@pytest.mark.parametrize("view,writer", STAFF_WRITES)
def test_staff_saves_answer_500(app, monkeypatch, view, writer, clash):
    viewer = SimpleNamespace(is_admin=True)
    monkeypatch.setattr(staff, "_viewer", lambda: (SimpleNamespace(id=1), viewer, None))
    monkeypatch.setattr(staff, "_admin_only", lambda: (SimpleNamespace(id=1), None))
    assert _answer(app, monkeypatch, staff, view, writer, {}, clash) == (500, False, 1)


@pytest.mark.parametrize("clash", CLASHES, ids=("먼저 만듦", "겹친 줄"))
@pytest.mark.parametrize("view,writer,body", PANEL_WRITES)
def test_panel_saves_answer_500(app, monkeypatch, view, writer, body, clash):
    monkeypatch.setattr(panel_api, "_admin", lambda: (1, None))
    monkeypatch.setattr(panel_api, "read_catalog", lambda: SimpleNamespace(products=()))
    assert _answer(app, monkeypatch, panel_api, view, writer, body, clash) == (500, False, 1)


@pytest.mark.parametrize("clash", CLASHES, ids=("먼저 만듦", "겹친 줄"))
def test_fix_decision_answers_500(app, monkeypatch, clash):
    monkeypatch.setattr(fix_api, "_admin", lambda: (SimpleNamespace(id=1), None))
    assert _answer(app, monkeypatch, fix_api, "cs_agent_fix_decide", "decide", {}, clash) == (500, False, 1)


@pytest.mark.parametrize("clash", CLASHES, ids=("먼저 만듦", "겹친 줄"))
def test_releasing_a_queued_run_only_rolls_back(monkeypatch, clash):
    def refuse(*_args, **_kwargs):
        raise clash

    session = _Session()
    monkeypatch.setattr(staff, "update_run", refuse)
    staff._release_queued(session, 1)
    assert session.rolled_back == 1
