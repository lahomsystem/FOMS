"""사용자 저장과 가입 신청 · 재설정 요청 처리에서 그냥 지나치던 자리를 본다.

저장이 실패하면 고치던 것을 버려야 한다. 버리지 않으면 같은 요청의 다음 저장에 딸려 들어가므로,
실패한 뒤에 한 번 더 커밋하고 표를 읽는다.
"""
from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest
from sqlalchemy import event
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from werkzeug.datastructures import MultiDict

from db import db_session
from foms.areas.company_admin.service import user_requests, user_save
from foms.areas.company_admin.service.outcome import Outcome
from models import User
from tests.support import company_admin_people as people
from tests.support.company_admin_compare import Both, ask_both, read_rows

LIST = "/admin/users"
ADD = {"username": "fresh", "password": people.PASSWORD, "name": "새사람", "role": "STAFF", "team": "SALES"}
CHANGED = "팀이 바뀌어 따로 고른 메뉴를 지웠습니다. 새 팀 기본 메뉴를 따릅니다."


Act = Callable[[], Outcome]


def _add(boss: int) -> Act:
    return lambda: user_save.add_user(db_session, MultiDict(ADD), boss)


def _edit(boss: int) -> Act:
    user_id = people.add_person("maker")
    form = MultiDict({"username": "maker", "name": "고친이름", "role": "STAFF", "team": "SALES", "is_active": "on"})
    return lambda: user_save.edit_user(db_session, db_session.get(User, user_id), form, boss)


def _deactivate(boss: int) -> Act:
    user_id = people.add_person("maker")
    return lambda: user_requests.deactivate_user(db_session, user_id, boss)


def _approve(boss: int) -> Act:
    user_id = people.add_waiting()
    return lambda: user_requests.approve_signup(db_session, user_id, MultiDict({"role": "STAFF", "team": "SALES"}), boss)


def _reject(boss: int) -> Act:
    user_id = people.add_waiting()
    return lambda: user_requests.reject_signup(db_session, user_id, boss)


def _close(boss: int) -> Act:
    request_id = people.add_reset_request(people.add_person("forgot"))
    return lambda: user_requests.close_reset_request(db_session, request_id, "done", boss)


def _what_matters() -> list[Any]:
    rows = read_rows()
    users = [(row["username"], row["name"], row["role"], row["is_active"], row["approval_status"]) for row in rows["users"]]
    return [users, [row["status"] for row in rows["password_reset_requests"]]]


def _call_with_failing_commit(act: Act, error: Exception) -> Outcome:
    def stop(_session: Session) -> None:
        raise error

    event.listen(Session, "before_commit", stop)
    try:
        return act()
    finally:
        event.remove(Session, "before_commit", stop)


FAILURES = {
    "add": (_add, RuntimeError("가짜 오류"), None),
    "edit": (_edit, RuntimeError("가짜 오류"), None),
    "deactivate": (_deactivate, RuntimeError("가짜 오류"), None),
    "deactivate-reference": (_deactivate, IntegrityError("가짜 문장", {}, Exception("가짜 참조")), None),
    "approve": (_approve, RuntimeError("가짜 오류"), "auth approve_user commit"),
    "reject": (_reject, RuntimeError("가짜 오류"), "auth reject_user commit"),
    "reset": (_close, RuntimeError("가짜 오류"), "auth handle_reset_request commit"),
}


@pytest.mark.parametrize("name", FAILURES)
def test_failed_save_is_thrown_away_and_recorded(app, monkeypatch, name):
    prepare, error, label = FAILURES[name]
    recorded: list[str] = []
    monkeypatch.setattr(user_requests, "log_handled_exception", recorded.append)
    act = prepare(people.add_admin())
    before = _what_matters()
    outcome = _call_with_failing_commit(act, error)
    db_session.commit()
    assert _what_matters() == before
    assert not outcome.is_saved and outcome.notices[-1].kind == "error"
    assert recorded == ([label] if label else [])


def test_blocked_rejection_is_thrown_away(app, monkeypatch):
    """지울 수 없는 기록이 걸려 거절을 멈추면, 그 전에 끊어 놓은 것도 되돌린다."""
    boss, user_id = people.add_admin(), people.add_waiting()

    def block(db: Any, found: int) -> None:
        db.get(User, found).name = "끊다가만이름"
        raise user_requests.UserDeletionBlockedError("가짜 까닭")

    monkeypatch.setattr(user_requests, "detach_user_references_for_delete", block)
    outcome = user_requests.reject_signup(db_session, user_id, boss)
    db_session.commit()
    assert db_session.get(User, user_id).name == "newbie 가짜"
    assert outcome.notices[0].text == "가짜 까닭" and not outcome.is_saved


def test_finished_request_says_it_was_saved(app):
    assert _approve(people.add_admin())().is_saved


@pytest.fixture
def ask(app, monkeypatch):
    """관리자로 두 코드에 같은 요청을 한다."""
    boss = people.add_admin()

    def send(url: str, form: dict[str, Any]) -> Both:
        both = ask_both(app, monkeypatch, boss, "POST", url, form)
        assert both.new == both.old
        return both

    return send


def _form(user_id: int, **change: Any) -> dict[str, Any]:
    user = db_session.get(User, user_id)
    form = {"username": user.username, "name": user.name, "role": user.role, "team": user.team or "", "is_active": "on"}
    return {**form, **change}


def _saved(both: Both, user_id: int) -> dict[str, Any]:
    return next(row for row in both.new.rows["users"] if row["id"] == user_id)


def _texts(both: Both) -> list[str]:
    return [text for _kind, text in both.new.notices]


def test_refused_turn_on_also_throws_away_the_new_username(ask):
    user_id = people.add_person("sleeper", is_legacy=True, is_active=False)
    both = ask(f"{LIST}/edit/{user_id}", _form(user_id, username="woken"))
    saved = _saved(both, user_id)
    assert saved["username"] == "sleeper" and not saved["is_active"]
    assert "sleeper" in str(both.new.page) and "woken" not in str(both.new.page)


def test_old_style_account_that_is_already_on_saves_without_a_new_password(ask):
    user_id = people.add_person("worker", is_legacy=True)
    both = ask(f"{LIST}/edit/{user_id}", _form(user_id, name="고친이름"))
    assert both.new.status == 302 and _saved(both, user_id)["name"] == "고친이름"


def test_same_factory_says_nothing_about_drawings_in_progress(ask):
    user_id = people.add_person("maker", team="PRODUCTION")
    people.add_held_marks(user_id)
    both = ask(f"{LIST}/edit/{user_id}", _form(user_id, name="고친이름"))
    assert _texts(both) == ["사용자 정보가 성공적으로 업데이트되었습니다."]


def test_same_team_does_not_say_the_picked_menu_was_cleared(ask):
    choice = {"add": ["settlement"], "remove": []}
    user_id = people.add_person("seller", menu_choice=choice)
    both = ask(f"{LIST}/edit/{user_id}", _form(user_id, name="고친이름"))
    assert CHANGED not in _texts(both) and _saved(both, user_id)["menu_choice"] == choice


def test_boxes_that_were_not_on_the_page_keep_their_saved_values(ask):
    choice = {"add": ["settlement"], "remove": []}
    user_id = people.add_person("seller", menu_choice=choice, notification_off=["keep_me"])
    saved = _saved(ask(f"{LIST}/edit/{user_id}", _form(user_id, name="고친이름")), user_id)
    assert saved["notification_off"] == ["keep_me"] and saved["menu_choice"] == choice


def test_signup_approved_with_an_empty_team_has_no_team(ask):
    user_id = people.add_waiting()
    both = ask(f"{LIST}/approve/{user_id}", {"role": "STAFF", "team": ""})
    saved = _saved(both, user_id)
    assert saved["approval_status"] == "ACTIVE" and saved["team"] is None


def test_note_about_held_drawings_uses_the_username_when_there_is_no_name(app):
    user = db_session.get(User, people.add_person("maker", team="PRODUCTION"))
    people.add_held_marks(user.id)
    user.name = ""
    assert user_save.held_marks_note(db_session, user, 1).startswith("maker")
