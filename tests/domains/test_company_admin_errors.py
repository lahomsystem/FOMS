"""저장하다가, 또는 저장한 뒤 기록하다가 오류가 났을 때 두 코드가 같은 안내를 하고 같은 줄을 남기는지 본다."""
from __future__ import annotations

import importlib
from collections.abc import Callable
from typing import Any

import pytest
from flask import has_request_context, request
from sqlalchemy import event
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from tests.support import company_admin_people as people
from tests.support.company_admin_compare import Both, ask_both, read_rows

LIST = "/admin/users"
EDIT = {"username": "maker_two", "name": "고친이름", "role": "MANAGER", "team": "CS", "is_active": "on"}
ADD = {"username": "fresh", "password": people.PASSWORD, "name": "새사람", "role": "STAFF", "team": "SALES"}

#: 요청 이름 → 주소와 폼을 만드는 함수
REQUESTS: dict[str, Callable[[], tuple[str, dict[str, Any]]]] = {
    "add": lambda: (f"{LIST}/add", ADD),
    "edit": lambda: (f"{LIST}/edit/{people.add_person('maker')}", {**EDIT, "new_password": "Zyxwvu98"}),
    "delete": lambda: (f"{LIST}/delete/{people.add_person('maker')}", {}),
    "approve": lambda: (f"{LIST}/approve/{people.add_waiting()}", {"role": "STAFF", "team": "SALES"}),
    "reject": lambda: (f"{LIST}/reject/{people.add_waiting()}", {}),
    "reset": lambda: (f"/admin/password-reset/{people.add_reset_request(people.add_person('forgot'))}/handle", {"action": "done"}),
}


@pytest.fixture
def ask(app, monkeypatch):
    boss = people.add_admin()

    def send(name: str) -> tuple[dict[str, Any], Both]:
        url, form = REQUESTS[name]()
        before = read_rows()
        both = ask_both(app, monkeypatch, boss, "POST", url, form)
        assert both.new == both.old
        return before, both

    return send


@pytest.fixture
def fail_at_commit():
    """사용자 관리 저장이 커밋할 때 오류를 낸다. 바꿔 끼울 오류를 넘겨 부른다."""
    listeners = []

    def start(error: Exception) -> None:
        def stop(_session: Session) -> None:
            if has_request_context() and request.method == "POST":
                raise error

        event.listen(Session, "before_commit", stop)
        listeners.append(stop)

    yield start
    for listener in listeners:
        event.remove(Session, "before_commit", listener)


ERRORS = {"any": RuntimeError("가짜 오류"), "integrity": IntegrityError("가짜 문장", {}, Exception("가짜 참조"))}
#: 저장하지 못했을 때 화면에 뜨는 글
NOT_SAVED = {
    "add": "사용자를 추가하지 못했습니다. 잠시 뒤 다시 해 주세요.",
    "edit": "사용자 정보를 저장하지 못했습니다. 고친 내용을 다시 적고 저장해 주세요.",
}


@pytest.mark.parametrize("error", ERRORS)
@pytest.mark.parametrize("name", REQUESTS)
def test_nothing_is_saved_when_commit_fails(ask, fail_at_commit, name, error):
    fail_at_commit(ERRORS[error])
    before, both = ask(name)
    assert _usernames(both.new.rows) == _usernames(before) and both.new.rows["security_logs"] == []
    _says_it_failed(both, name)


@pytest.mark.parametrize("name", REQUESTS)
def test_saved_rows_stay_when_the_log_fails_after_commit(ask, monkeypatch, name):
    def fail(*_args: Any, **_kwargs: Any) -> None:
        raise RuntimeError("가짜 기록 오류")

    for module in ("foms.web.auth.routes", "foms.areas.company_admin.service.user_save", "foms.areas.company_admin.service.user_requests"):
        monkeypatch.setattr(importlib.import_module(module), "log_access", fail)
    before, both = ask(name)
    assert both.new.rows["users"] != before["users"] or both.new.rows["password_reset_requests"] != before["password_reset_requests"]
    _says_it_failed(both, name)


@pytest.mark.parametrize(("name", "said"), [("add", "사용자 추가 실패"), ("edit", "사용자 수정 실패")])
def test_a_failed_save_leaves_only_the_kind_of_error_in_the_log(ask, fail_at_commit, caplog, name, said):
    fail_at_commit(ERRORS["integrity"])
    ask(name)
    for place in ("foms.web.auth.routes", "foms.areas.company_admin.service.user_save"):
        left = [one for one in caplog.records if one.name == place]
        assert [(one.getMessage(), one.exc_info) for one in left] == [(f"{said}: IntegrityError", None)]


def _usernames(rows: dict[str, Any]) -> list[tuple[Any, ...]]:
    return [(row["username"], row["name"], row["is_active"], row["approval_status"]) for row in rows["users"]]


def _says_it_failed(both: Both, name: str) -> None:
    """저장하지 못했다고 알리고, 컴퓨터가 낸 오류 글은 보이지 않는다."""
    said = _said(both)
    assert NOT_SAVED.get(name, "오류") in said or name not in NOT_SAVED and "실패" in said
    assert "가짜 오류" not in said and "가짜 문장" not in said and "가짜 기록 오류" not in said


def _said(both: Both) -> str:
    return " ".join(text for _kind, text in both.new.notices) + (both.new.page or {}).get("text", "")
