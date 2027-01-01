"""내 정보: 옛 코드와 새 코드가 같은 답 · 세션 · 기록 · 저장을 남기는가."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest
from flask import g, get_flashed_messages, session

import foms.services.auth.freelancer_edit_guards as freelancer
from db import db_session
from models import SecurityLog, User
from tests.areas.account.both_sides import (  # noqa: F401 — both 는 fixture 다.
    NEW_PASSWORD,
    PASSWORD,
    WRONG_PASSWORD,
    BothSides,
    Visitor,
    add_user,
    both,
    breaking,
)

CHANGE = {"current_password": PASSWORD, "new_password": NEW_PASSWORD, "confirm_password": NEW_PASSWORD}
SAVED = ("success", "프로필이 업데이트되었습니다.")


def _hong() -> int:
    return add_user("hong")


def _me() -> User:
    db_session.remove()
    return db_session.query(User).one()


def _save(both: BothSides, **form: str) -> Any:
    """로그인해 내 정보를 저장하고, 새 코드가 준 답을 돌려준다."""
    def act(browser: Visitor, _user_id: int) -> None:
        browser.sign_in("hong")
        browser.get("/profile")
        browser.post("/profile", **form)
        browser.get("/profile")

    return both(_hong, act)[2]


def test_name(both: BothSides) -> None:
    page = _save(both, name="김철수")
    assert (page.goes_to, page.notices) == ("/profile", [SAVED])
    assert _me().name == "김철수"


def test_password(both: BothSides) -> None:
    page = _save(both, name="김철수", **CHANGE)
    assert page.notices == [("success", "비밀번호가 성공적으로 변경되었습니다."), SAVED]
    assert page.login["sv"] == _me().session_version == 1
    log = db_session.query(SecurityLog).order_by(SecurityLog.id.desc()).first()
    assert (log.message, log.user_id) == ("비밀번호 변경 완료", _me().id)


@pytest.mark.parametrize("empty", list(CHANGE))
def test_one_password_box_left_empty(both: BothSides, empty: str) -> None:
    assert _save(both, name="김철수", **{**CHANGE, empty: ""}).notices == [SAVED]
    assert not _me().session_version


@pytest.mark.parametrize(("wrong", "text"), [
    ({"current_password": WRONG_PASSWORD, "confirm_password": "다름"}, "현재 비밀번호가 일치하지 않습니다."),
    ({"new_password": "abc"}, "새 비밀번호가 일치하지 않습니다."),
    ({"new_password": "abc", "confirm_password": "abc"}, "비밀번호는"),
])
def test_wrong_password_boxes(both: BothSides, wrong: dict[str, str], text: str) -> None:
    page = _save(both, name="김철수", **{**CHANGE, **wrong})
    assert page.status == 200
    assert text in page.text
    assert (_me().name, _me().session_version or 0) == ("김철수", 0)


def test_empty_name(both: BothSides) -> None:
    assert "이름을 입력해주세요." in _save(both, name="", **CHANGE).text
    assert _me().name == "홍길동"


def test_not_saved(both: BothSides) -> None:
    def act(browser: Visitor, _user_id: int) -> None:
        browser.sign_in("hong")
        with breaking(User, "before_update"):
            browser.post("/profile", name="김철수")

    page = both(_hong, act)[1]
    assert page.status == 200
    assert "내 정보를 저장하지 못했습니다. 고친 내용을 다시 적고 저장해 주세요." in page.text
    assert "저장하지 못함" not in page.text  # 컴퓨터가 낸 오류 글
    assert _me().name == "홍길동"


def test_freelancer_keeps_the_name(both: BothSides, monkeypatch: Any) -> None:
    monkeypatch.setattr(freelancer, "is_freelancer_user", lambda _user: True)
    page = _save(both, name="김철수", **CHANGE)
    assert [text for _, text in page.notices] == [
        freelancer.PROFILE_NAME_LOCKED_MSG, "비밀번호가 성공적으로 변경되었습니다.", SAVED[1],
    ]
    assert _me().name == "홍길동"


def test_not_signed_in(both: BothSides) -> None:
    page = both(_hong, lambda browser, _user_id: browser.get("/profile?tab=1"))[0]
    assert page.goes_to == "/login?next=/profile?tab%3D1"
    assert page.notices == [("error", "로그인이 필요합니다.")]


@pytest.mark.parametrize("areas", ["", "account"])
def test_person_deleted_during_the_request(app: Any, monkeypatch: Any, areas: str) -> None:
    """요청을 받은 뒤 계정이 지워지면 로그인 화면으로 보낸다."""
    monkeypatch.setenv("FOMS_NEW_AREAS", areas)
    with app.test_request_context("/profile"):
        session["user_id"] = 9999
        g.current_user = SimpleNamespace(is_active=True)
        response = app.view_functions["auth.profile"]()
        assert (response.status_code, response.location) == (302, "/login")
        assert get_flashed_messages() == ["사용자를 찾을 수 없습니다. 다시 로그인해주세요."]
        assert "user_id" not in session
