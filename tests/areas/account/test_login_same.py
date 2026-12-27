"""로그인과 로그아웃: 옛 코드와 새 코드가 같은 답 · 세션 · 기록을 남기는가."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

import foms.areas.account.routes.session as new_session
import foms.web.auth.routes as old_routes
from db import db_session
from foms.services import post_auth_navigation
from models import SecurityLog, User
from tests.areas.account.both_sides import (  # noqa: F401 — both 는 fixture 다.
    PASSWORD,
    WRONG_PASSWORD,
    BothSides,
    Visitor,
    add_user,
    both,
    breaking,
)

WRONG = "아이디 또는 비밀번호가 일치하지 않습니다."
LOCKED = "로그인 시도가 너무 많아 잠시 잠겼습니다. 2분 뒤 다시 시도해주세요."


@pytest.fixture(autouse=True)
def _lock_soon(monkeypatch: Any) -> None:
    monkeypatch.setenv("FOMS_LOGIN_LOCKOUT_THRESHOLD", "3")
    monkeypatch.setenv("FOMS_LOGIN_LOCKOUT_WINDOW_SECONDS", "60")
    monkeypatch.setenv("FOMS_LOGIN_LOCKOUT_SECONDS", "120")


def _logs() -> list[tuple[str | None, int | None, str, dict]]:
    db_session.remove()
    rows = db_session.query(SecurityLog).order_by(SecurityLog.id).all()
    return [(row.action, row.user_id, row.message, row.detail or {}) for row in rows]


def _team() -> dict[str, int]:
    """로그인할 때 갈래가 갈리는 사람들."""
    return {
        "hong": add_user("hong"),
        "off": add_user("off", is_active=False),
        "waiting": add_user("waiting", approval_status="PENDING"),
        "maker": add_user("maker", team="PRODUCTION"),
    }


def test_sign_in(both: BothSides) -> None:
    def act(browser: Visitor, _ids: Any) -> None:
        browser.get("/login?next=/erp/dashboard")
        browser.sign_in("hong", next="/erp/dashboard?tab=1")
        browser.get("/login")
        for next_url in ("//evil.example", "https://evil.example/", "/"):
            browser.another_browser()
            browser.sign_in("hong", next=next_url)
        browser.another_browser()
        browser.sign_in("maker")
        browser.get("/login")

    page, first, again, *others = both(_team, act)
    assert (page.status, first.status, first.goes_to) == (200, 302, "/erp/dashboard?tab=1")
    assert {key: value for key, value in first.login.items() if key != "_csrf_seed"} == {
        "user_id": 1, "username": "hong", "role": "STAFF", "sv": 0, "sid": "표지1", "_permanent": True,
    }
    assert first.notices == [("success", "홍길동님, 환영합니다!")]
    assert again.status == 302
    assert [seen.goes_to for seen in others[:3]] == ["/", "/", "/"]
    assert others[3].goes_to == others[4].goes_to == "/erp/production/home"
    action, user_id, message, detail = _logs()[0]
    assert (action, message, detail) == ("LOGIN_OK", f"로그인 성공: 사용자 hong (ID: {user_id})", {"username": "hong"})


def test_refused(both: BothSides) -> None:
    def act(browser: Visitor, _ids: Any) -> None:
        browser.sign_in("", PASSWORD)
        browser.sign_in("hong", "")
        browser.sign_in("nobody", WRONG_PASSWORD)
        browser.sign_in("off", PASSWORD)
        browser.sign_in("hong", WRONG_PASSWORD, next="/erp/dashboard")
        browser.sign_in("waiting", WRONG_PASSWORD)
        browser.sign_in("waiting", PASSWORD)

    seen = both(_team, act)
    texts = [
        "아이디와 비밀번호를 모두 입력해주세요.", "아이디와 비밀번호를 모두 입력해주세요.", WRONG,
        "비활성화된 계정입니다. 관리자에게 문의하세요.", WRONG, WRONG,
        "가입 승인 대기 중입니다. 관리자 승인 후 로그인할 수 있습니다.",
    ]
    for page, text in zip(seen, texts, strict=True):
        assert page.status == 200
        assert text in page.text
        assert "user_id" not in page.login
    logs = _logs()
    assert [detail["reason"] for *_, detail in logs] == [
        "unknown_username", "inactive_account", "bad_password", "bad_password", "pending_approval",
    ]
    assert not any(secret in repr(logs) for secret in (PASSWORD, WRONG_PASSWORD))


@pytest.mark.parametrize("username", ["hong", "nobody", "off"])
def test_locked_after_wrong_passwords(both: BothSides, username: str) -> None:
    def act(browser: Visitor, _ids: Any) -> None:
        for _ in range(4):
            browser.sign_in(username, WRONG_PASSWORD, next="/erp/dashboard")
        browser.sign_in(username, PASSWORD)
        browser.sign_in("", "")

    seen = both(_team, act)
    assert [page.status for page in seen] == [200, 200, 429, 429, 429, 200]
    assert all(page.headers["Retry-After"] == "120" and LOCKED in page.text for page in seen[2:5])
    assert [action for action, *_ in _logs()] == ["LOGIN_FAIL"] * 3 + ["LOGIN_LOCKED"]
    assert _logs()[-1][3]["scope"] == "ip"


def test_locked_for_the_whole_account(both: BothSides, monkeypatch: Any) -> None:
    monkeypatch.setenv("FOMS_LOGIN_LOCKOUT_THRESHOLD", "9")
    monkeypatch.setenv("FOMS_LOGIN_ACCOUNT_LOCKOUT_THRESHOLD", "3")

    def act(browser: Visitor, _ids: Any) -> None:
        for _ in range(3):
            browser.sign_in("hong", WRONG_PASSWORD)

    assert [page.status for page in both(_team, act)] == [200, 200, 429]
    _, _, message, detail = _logs()[-1]
    assert (detail["scope"], detail["threshold"]) == ("account", 3)
    assert "(계정 기준 연속 실패 3회)" in message


def test_right_password_clears_the_count(both: BothSides) -> None:
    def act(browser: Visitor, _ids: Any) -> None:
        for username in ("hong", "waiting"):
            for password in (WRONG_PASSWORD, WRONG_PASSWORD, PASSWORD, WRONG_PASSWORD, WRONG_PASSWORD):
                browser.another_browser()
                browser.sign_in(username, password)

    assert [page.status for page in both(_team, act)] == [200, 200, 302, 200, 200] + [200] * 5


def test_too_many_requests(both: BothSides, monkeypatch: Any) -> None:
    monkeypatch.setenv("FOMS_LOGIN_LOCKOUT_THRESHOLD", "90")

    def act(browser: Visitor, _ids: Any) -> None:
        for _ in range(12):
            browser.sign_in("hong", WRONG_PASSWORD)

    assert {page.status for page in both(_team, act)[-2:]} == {429}


def test_last_login_not_saved(both: BothSides) -> None:
    def act(browser: Visitor, _ids: Any) -> None:
        with breaking(User, "before_update"):
            browser.sign_in("hong")

    assert both(_team, act)[0].status == 302
    db_session.remove()
    assert db_session.query(User).filter_by(username="hong").one().last_login is None


@pytest.mark.parametrize("found", [None, "error"])
def test_session_of_someone_gone(both: BothSides, monkeypatch: Any, found: str | None) -> None:
    """요청을 받은 뒤 로그인한 사람을 다시 찾지 못하면 로그인부터 다시 하게 한다."""
    def look_up(_user_id: int) -> None:
        if found == "error":
            raise RuntimeError("읽지 못함")

    monkeypatch.setattr(old_routes, "get_user_by_id", look_up)
    monkeypatch.setattr(new_session, "get_user_by_id", look_up)

    def act(browser: Visitor, ids: dict[str, int]) -> None:
        browser.put_session(user_id=ids["hong"], username="hong", role="STAFF")
        browser.get("/login?next=/erp/dashboard")

    page = both(_team, act)[0]
    assert page.status == 200
    assert "기존 로그인 세션이 만료되어 다시 로그인해주세요." in page.text
    assert "user_id" not in page.login


def test_session_of_someone_turned_off(both: BothSides, monkeypatch: Any) -> None:
    """로그인해 있는 사이에 꺼진 계정은 로그인 화면부터 다시 본다."""
    def look_up(user_id: int) -> Any:
        return SimpleNamespace(id=user_id, is_active=False)

    monkeypatch.setattr(old_routes, "get_user_by_id", look_up)
    monkeypatch.setattr(new_session, "get_user_by_id", look_up)

    def act(browser: Visitor, ids: dict[str, int]) -> None:
        browser.put_session(user_id=ids["hong"], username="hong", role="STAFF")
        browser.get("/login")

    page = both(_team, act)[0]
    assert (page.status, "user_id" in page.login) == (200, False)


def test_phone_goes_to_the_phone_home(both: BothSides, monkeypatch: Any) -> None:
    """휴대폰에서는 로그인 · 가입 · 전환이 모두 휴대폰 첫 화면으로 보낸다."""
    monkeypatch.setattr(post_auth_navigation, "wizard_new_order_enabled", lambda _user_id: True)

    def seed() -> dict[str, int]:
        return {**_team(), "boss": add_user("boss", role="ADMIN")}

    def act(browser: Visitor, ids: dict[str, int]) -> None:
        browser.post("/login?mobile_app=1", username="boss", password=PASSWORD)
        for path in ("/login", "/register"):
            browser.get(f"{path}?mobile_app=1")
        browser.post(f"/switch-user/{ids['hong']}?mobile_app=1")
        browser.post("/switch-back?mobile_app=1")

    seen = both(seed, act)
    assert [page.goes_to for page in seen[:4]] == ["/erp/dashboard"] * 4


def test_logout(both: BothSides) -> None:
    def act(browser: Visitor, ids: dict[str, int]) -> None:
        browser.post("/logout")
        browser.sign_in("hong")
        browser.post("/logout")
        browser.put_session(user_id=ids["maker"], username="maker", role="STAFF")
        browser.post("/logout")

    seen = both(_team, act)
    assert [page.goes_to for page in (seen[0], *seen[2:])] == ["/login"] * 3
    assert seen[0].notices == []
    assert seen[2].login == {}
    db_session.remove()
    people = {user.username: user for user in db_session.query(User)}
    assert [entry["sid"] for entry in people["hong"].revoked_session_ids] == ["표지1"]
    assert (people["hong"].session_version or 0, people["maker"].session_version) == (0, 1)
    assert _logs()[-1][2] == f"로그아웃: 사용자 maker (ID: {people['maker'].id})"


def test_logout_after_the_account_is_gone(both: BothSides) -> None:
    """로그인해 있는 사이에 계정이 지워져도 로그아웃된다."""
    def act(browser: Visitor, ids: Any) -> None:
        browser.sign_in("hong")
        db_session.query(SecurityLog).delete()
        db_session.query(User).filter_by(id=ids["hong"]).delete()
        db_session.commit()
        browser.post("/logout")

    assert "user_id" not in both(_team, act)[-1].login


def test_logout_after_the_one_looking_is_gone(both: BothSides) -> None:
    """다른 사람으로 보고 있는 사이에 원래 계정이 지워져도 로그아웃된다."""
    def act(browser: Visitor, ids: dict[str, int]) -> None:
        browser.put_session(user_id=ids["hong"], username="hong", role="STAFF", impersonating_from=987654)
        browser.post("/logout")

    assert both(_team, act)[-1].login == {}
    db_session.remove()
    assert db_session.query(User).filter_by(username="hong").one().session_version == 1


@pytest.mark.parametrize("has_mark", [True, False])
def test_logout_while_seeing_as_someone(both: BothSides, has_mark: bool) -> None:
    def seed() -> dict[str, int]:
        return {"boss": add_user("boss", role="ADMIN"), "hong": add_user("hong")}

    def act(browser: Visitor, ids: dict[str, int]) -> None:
        if has_mark:
            browser.sign_in("boss")
        else:
            browser.put_session(user_id=ids["boss"], username="boss", role="ADMIN")
        browser.post(f"/switch-user/{ids['hong']}")
        browser.post("/logout")

    assert both(seed, act)[-1].login == {}
    db_session.remove()
    for user in db_session.query(User):
        assert bool(user.revoked_session_ids) is has_mark
        assert (user.session_version or 0) == (0 if has_mark else 1)
