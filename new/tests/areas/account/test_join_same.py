"""가입 신청과 비밀번호 재설정 요청: 옛 코드와 새 코드가 같은 답 · 기록 · 저장을 남기는가."""

from __future__ import annotations

from typing import Any

import pytest

from db import db_session
from foms.areas.account import service
from foms.core.auth import TEAMS as NEW_TEAMS
from foms.web.auth.routes import TEAMS as OLD_TEAMS
from models import Notification, PasswordResetRequest, SecurityLog, User
from tests.areas.account.both_sides import (  # noqa: F401 — both 는 fixture 다.
    PASSWORD,
    BothSides,
    Visitor,
    add_user,
    both,
    breaking,
)

FORM = {"username": " kim ", "name": " 김철수 ", "password": PASSWORD, "confirm_password": PASSWORD, "team": "CS"}
RESET = "/password-reset/request"


@pytest.fixture(autouse=True)
def _no_request_limit(app: Any, monkeypatch: Any) -> None:
    """한 시간에 다섯 번만 받는 한도에 걸리지 않게 한다."""
    for limiter in app.extensions.get("limiter", set()):
        monkeypatch.setattr(limiter, "enabled", False)


def _boss() -> int:
    return add_user("boss", role="ADMIN")


def _nobody() -> None:
    """아무도 없는 채로 시작한다."""


def _count(model: type) -> int:
    db_session.remove()
    return db_session.query(model).count()


def test_team_names() -> None:
    assert dict(NEW_TEAMS) == dict(OLD_TEAMS)


def test_first_person_becomes_admin(both: BothSides) -> None:
    def act(browser: Visitor, _seed: Any) -> None:
        browser.get("/register")
        browser.post("/register", **FORM)
        browser.get("/register")

    _, done, _ = both(_nobody, act)
    assert done.goes_to == "/login"
    assert done.notices == [("success", "관리자 계정이 성공적으로 등록되었습니다. 로그인해주세요.")]
    user = db_session.query(User).one()
    assert (user.username, user.name, user.role, user.team, user.approval_status) == (
        "kim", "김철수", "ADMIN", None, "ACTIVE")
    log = db_session.query(SecurityLog).one()
    assert (log.action, log.target_id, log.detail) == ("USER_BOOTSTRAP", user.id, {"username": "kim", "role": "ADMIN"})


@pytest.mark.parametrize("team", [*OLD_TEAMS, ""])
def test_others_wait_for_approval(both: BothSides, team: str) -> None:
    done = both(_boss, lambda browser, _seed: browser.post("/register", **{**FORM, "team": team}))[0]
    assert done.notices == [("success", "가입 신청이 접수되었습니다. 관리자 승인 후 로그인할 수 있습니다.")]
    user = db_session.query(User).filter_by(username="kim").one()
    assert (user.role, user.team, user.approval_status) == ("VIEWER", team or None, "PENDING")
    assert f"희망 팀: {OLD_TEAMS.get(team, '미지정')}." in db_session.query(Notification).first().message
    assert PASSWORD not in db_session.query(SecurityLog).one().message


@pytest.mark.parametrize(("wrong", "text"), [
    *(({key: ""}, "모든 필수 필드를 입력해주세요.") for key in ("username", "name", "password", "confirm_password")),
    ({"username": "  "}, "모든 필수 필드를 입력해주세요."),
    ({"username": "k"}, "사용자 아이디는 2~64자여야 합니다."),
    ({"username": "k" * 65}, "사용자 아이디는 2~64자여야 합니다."),
    ({"confirm_password": "다름", "password": "약함"}, "비밀번호가 일치하지 않습니다."),
    ({"password": "abc", "confirm_password": "abc", "team": "없는팀"}, "비밀번호는"),
    ({"team": "없는팀", "username": "boss"}, "유효하지 않은 팀입니다."),
    ({"username": "boss"}, "이미 존재하는 아이디입니다."),
])
def test_wrong_form(both: BothSides, wrong: dict[str, str], text: str) -> None:
    page = both(_boss, lambda browser, _seed: browser.post("/register", **{**FORM, **wrong}))[0]
    assert page.status == 200
    assert text in page.text
    assert _count(User) == 1


@pytest.mark.parametrize("username", ["kk", "k" * 64])
def test_shortest_and_longest_username(both: BothSides, username: str) -> None:
    both(_boss, lambda browser, _seed: browser.post("/register", **{**FORM, "username": username}))
    assert db_session.query(User).filter_by(username=username).one().approval_status == "PENDING"


@pytest.mark.parametrize("missing", list(FORM))
def test_box_not_sent(both: BothSides, missing: str) -> None:
    form = {key: value for key, value in FORM.items() if key != missing}
    page = both(_boss, lambda browser, _seed: browser.post("/register", **form))[0]
    assert page.status == (302 if missing == "team" else 200)


def test_reset_without_a_username(both: BothSides) -> None:
    """아이디 칸이 없거나 비었으면 아무것도 적지 않고 화면만 다시 보인다."""
    def act(browser: Visitor, _seed: Any) -> None:
        browser.post("/password-reset/request")
        browser.post("/password-reset/request", username="  ")

    assert [page.status for page in both(_boss, act)] == [200, 200]
    assert db_session.query(PasswordResetRequest).count() == 0


def test_database_still_works_after_a_failed_save(app: Any) -> None:
    """저장이 틀어진 뒤에도 같은 요청 안에서 자료를 읽을 수 있다."""
    with app.test_request_context("/register"):
        with breaking(User, "before_insert"), pytest.raises(service.Refusal):
            service.join(db_session, FORM, is_first=True)
        assert db_session.query(User).count() == 0
        with breaking(PasswordResetRequest, "before_insert"):
            service.ask_password_reset(db_session, "boss", None)
        assert db_session.query(PasswordResetRequest).count() == 0


@pytest.mark.parametrize("seed", [_nobody, _boss])
def test_join_not_saved(both: BothSides, seed: Any) -> None:
    def act(browser: Visitor, _seed: Any) -> None:
        with breaking(User, "before_insert"):
            browser.post("/register", **FORM)
        with breaking(Notification, "before_insert"):
            browser.post("/register", **{**FORM, "username": "lee"})

    failed = both(seed, act)[0]
    assert failed.status == 200
    assert "가입 신청 처리 중 오류가 발생했습니다. 잠시 후 다시 시도해주세요." in failed.text


def test_signed_in_people_are_sent_away(both: BothSides) -> None:
    def act(browser: Visitor, _seed: Any) -> None:
        browser.sign_in("boss")
        for path in ("/register", RESET):
            browser.get(path)
            browser.post(path, **FORM)

    assert [page.goes_to for page in both(_boss, act)[1:]] == ["/", "/", "/profile", "/profile"]


def test_reset_request(both: BothSides) -> None:
    """아이디가 있든 없든, 이미 요청했든, 저장하지 못했든 답이 같다."""
    def act(browser: Visitor, _seed: Any) -> None:
        for username in (" boss ", "nobody", "boss"):
            browser.another_browser()
            browser.post(RESET, username=username)
        with breaking(PasswordResetRequest, "before_insert"):
            browser.another_browser()
            browser.post(RESET, username="someone")
        browser.another_browser()
        browser.get(RESET)
        browser.post(RESET, username="  ")

    *asked, page, empty = both(_boss, act)
    assert {(seen.status, seen.goes_to, seen.text, str(seen.session)) for seen in asked} == {
        (302, "/login", asked[0].text, str(asked[0].session)),
    }
    assert asked[0].notices == [("success", "재설정 요청이 접수되었습니다. 관리자가 확인 후 처리합니다.")]
    assert page.status == empty.status == 200
    assert "아이디를 입력해주세요." in empty.text
    assert _count(PasswordResetRequest) == 2
    assert _count(SecurityLog) == 2
