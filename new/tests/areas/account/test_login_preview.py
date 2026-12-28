"""관리자가 제 브라우저에서만 새 로그인 화면을 하루 동안 먼저 보는 길."""

from __future__ import annotations

import time
from typing import Any

import pytest
from itsdangerous import TimestampSigner

from foms.platform import area_switch, login_preview
from tests.areas.account.both_sides import PASSWORD, WRONG_PASSWORD, add_user
from tests.areas.ship_assign.conftest import modes  # noqa: F401 — fixture 다.

SCREEN = "/admin/area-switches"


@pytest.fixture()
def browser(app: Any, modes: dict[str, str]) -> Any:  # noqa: F811 — 위에서 가져온 fixture 다.
    """새 로그인 화면을 '관리자만'으로 켜 두고, 관리자가 먼저 보기를 누른 뒤 로그아웃한 브라우저."""
    modes["account"] = modes["frame"] = "admin"
    add_user("boss", role="ADMIN")
    add_user("staff")
    client = _signed_in(app, "boss")
    assert client.post(SCREEN, data={"login_preview": "on"}).status_code == 302
    client.post("/logout")
    return client


def _signed_in(app: Any, username: str) -> Any:
    for limiter in app.extensions.get("limiter", set()):
        limiter.reset()
    client = app.test_client()
    assert client.post("/login", data={"username": username, "password": PASSWORD}).status_code == 302
    return client


def _is_new(client: Any, path: str = "/login", area: str = "account") -> bool:
    """이 브라우저로 path 를 열면 그 구역의 새 코드가 답하는가."""
    with client:
        assert client.get(path).status_code == 200
        return area_switch.uses_new(area)


@pytest.mark.parametrize("path", ["/login", "/register", "/password-reset/request"])
def test_only_the_browser_that_asked_sees_it(app: Any, browser: Any, path: str) -> None:
    assert _is_new(browser, path)
    assert _is_new(browser, path, "frame")
    assert not _is_new(app.test_client(), path)


def test_the_page_itself_is_the_new_one(app: Any, browser: Any) -> None:
    assert b"account-login" in browser.get("/login").data
    assert b"account-login" in browser.post("/login", data={"username": "boss", "password": WRONG_PASSWORD}).data
    assert b"account-login" not in app.test_client().get("/login").data


def test_other_areas_stay_old(browser: Any, modes: dict[str, str]) -> None:  # noqa: F811
    modes["board"] = "admin"
    assert not _is_new(browser, area="board")


@pytest.mark.parametrize(("username", "is_new"), [("staff", False), ("boss", True)])
def test_after_signing_in_only_the_role_counts(browser: Any, username: str, is_new: bool) -> None:
    assert browser.post("/login", data={"username": username, "password": PASSWORD}).status_code == 302
    assert _is_new(browser, "/profile") is is_new


@pytest.mark.parametrize(("later", "is_new"), [(login_preview.SECONDS - 60, True), (login_preview.SECONDS + 60, False)])
def test_ends_after_a_day(browser: Any, monkeypatch: pytest.MonkeyPatch, later: int, is_new: bool) -> None:
    monkeypatch.setattr(TimestampSigner, "get_timestamp", lambda _self: int(time.time()) + later)
    assert _is_new(browser) is is_new


def test_stopping(app: Any, browser: Any) -> None:
    browser.post("/login", data={"username": "boss", "password": PASSWORD})
    assert "그만 보기" in browser.get(SCREEN).text
    browser.post(SCREEN, data={"login_preview": "off"})
    browser.post("/logout")
    assert not _is_new(browser)


@pytest.mark.parametrize(("mode", "is_new"), [("old", False), ("all", True)])
def test_the_switch_comes_first(browser: Any, modes: dict[str, str], mode: str, is_new: bool) -> None:  # noqa: F811
    modes["account"] = mode
    assert _is_new(browser) is is_new


def test_made_up_cookies_do_nothing(app: Any, browser: Any) -> None:
    """우리가 서명한 다른 쿠키(로그인 세션)의 값을 옮겨 적어도 듣지 않는다."""
    visitor = _signed_in(app, "staff")
    session = visitor.get_cookie(app.config["SESSION_COOKIE_NAME"]).value
    for value in ("on", "", session):
        client = app.test_client()
        client.set_cookie("foms_new_login", value)
        assert not _is_new(client)


def test_only_admins_can_start_it(app: Any, browser: Any) -> None:
    staff = _signed_in(app, "staff")
    staff.post(SCREEN, data={"login_preview": "on"})
    assert staff.get_cookie("foms_new_login") is None


@pytest.mark.parametrize(("account", "frame", "is_shown"), [
    ("old", "old", False), ("all", "all", False), ("admin", "admin", True), ("admin", "old", True), ("all", "admin", True),
    ("old", "admin", False),  # 바깥 틀만 새것이고 로그인 화면은 옛것이다
])
def test_button_is_there_only_when_it_works(app: Any, modes: dict[str, str], account: str, frame: str,  # noqa: F811
                                            is_shown: bool) -> None:
    modes.update(account=account, frame=frame)
    add_user("boss", role="ADMIN")
    assert ("하루 동안 보기" in _signed_in(app, "boss").get(SCREEN).text) is is_shown
