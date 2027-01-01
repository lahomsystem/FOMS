"""다른 사람으로 보기: 옛 코드와 새 코드가 같은 답 · 세션 · 기록을 남기는가."""

from __future__ import annotations

from typing import Any

import pytest

import foms.areas.account.routes.session as new_session
import foms.web.auth.routes as old_routes
from db import db_session
from models import SecurityLog
from tests.areas.account.both_sides import BothSides, Visitor, add_user, both  # noqa: F401 — both 는 fixture 다.

FROM_LIST = {"Referer": "http://localhost/admin/users"}


def _people() -> dict[str, int]:
    return {
        "boss": add_user("boss", role="ADMIN", name="이영희", session_version=4),
        "hong": add_user("hong", session_version=2),
        "off": add_user("off", is_active=False),
        "builder": add_user("builder", team="CONSTRUCTION"),
        "maker": add_user("maker", team="PRODUCTION"),
    }


def _switch(browser: Visitor, ids: dict[str, int], name: str, headers: dict[str, str] | None = None) -> None:
    browser.another_browser()
    browser.sign_in("boss")
    browser.post(f"/switch-user/{ids[name]}", headers)


def test_switch_and_back(both: BothSides) -> None:
    def act(browser: Visitor, ids: dict[str, int]) -> None:
        _switch(browser, ids, "hong", FROM_LIST)
        browser.post("/switch-back", FROM_LIST)
        browser.post("/switch-back")

    _, there, back, again = both(_people, act)
    assert there.goes_to == back.goes_to == FROM_LIST["Referer"]
    assert (there.login["username"], there.login["sv"], there.login["impersonator_sv"]) == ("hong", 2, 4)
    assert (back.login["username"], back.login["sv"]) == ("boss", 4)
    assert not {"impersonating_from", "impersonator_sv"} & back.login.keys()
    assert again.notices[-1] == ("info", "전환된 상태가 아닙니다.")
    logs = db_session.query(SecurityLog).order_by(SecurityLog.id).all()
    assert [(log.action, log.target_type) for log in logs[1:]] == [("IMPERSONATE", "user"), (None, None)]


@pytest.mark.parametrize("name", ["hong", "builder", "maker"])
def test_first_page_after_switch(both: BothSides, name: str) -> None:
    def act(browser: Visitor, ids: dict[str, int]) -> None:
        _switch(browser, ids, name)
        _switch(browser, ids, name, FROM_LIST)

    places = {"hong": "/", "builder": "/erp/shipment", "maker": "/erp/production/home"}
    assert both(_people, act)[1].goes_to == places[name]


def test_switching_again_belongs_to_the_first_admin(both: BothSides) -> None:
    """다른 관리자로 들어가 있는 동안 또 바꿔도 돌아올 사람과 기록에 남는 사람은 처음 관리자다."""
    def people() -> dict[str, int]:
        return {**_people(), "other": add_user("other", role="ADMIN", session_version=9)}

    def act(browser: Visitor, ids: dict[str, int]) -> None:
        _switch(browser, ids, "other")
        for name in ("other", "hong"):
            browser.post(f"/switch-user/{ids[name]}")
        browser.post("/switch-back")
        _switch(browser, ids, "other")
        browser.post(f"/switch-user/{ids['boss']}")

    _, _, same, second, back, _, _, home = both(people, act)
    assert same.notices[-1] == ("info", "이미 본인 계정입니다.")
    assert (second.login["username"], second.login["impersonator_sv"]) == ("hong", 4)
    assert second.login["impersonating_from"] == back.login["user_id"]
    for page in (back, home):
        assert (page.login["username"], page.login["sv"]) == ("boss", 4)
        assert not {"impersonating_from", "impersonator_sv"} & page.login.keys()
    logs = db_session.query(SecurityLog).filter(SecurityLog.action == "IMPERSONATE").all()
    assert {log.user_id for log in logs} == {back.login["user_id"]} and len(logs) == 3


def test_cannot_switch(both: BothSides) -> None:
    def act(browser: Visitor, ids: dict[str, int]) -> None:
        ids = {**ids, "nobody": 9999}
        for name in ("nobody", "off", "boss"):
            _switch(browser, ids, name)
            _switch(browser, ids, name, FROM_LIST)
        browser.another_browser()
        browser.post(f"/switch-user/{ids['hong']}")
        browser.post("/switch-back")
        browser.sign_in("hong")
        browser.post(f"/switch-user/{ids['boss']}")

    seen = both(_people, act)
    tried = seen[1:12:2]
    assert [page.goes_to for page in tried] == ["/", FROM_LIST["Referer"]] * 3
    assert [page.notices[-1][1] for page in tried[::2]] == [
        "대상 사용자를 찾을 수 없습니다.", "비활성화된 사용자로 전환할 수 없습니다.", "이미 본인 계정입니다.",
    ]
    assert not any("impersonating_from" in page.login for page in seen)
    assert seen[12].goes_to.startswith("/login?next=/switch-user/")
    assert seen[-1].status == 403


@pytest.mark.parametrize(("referrer", "place"), [
    ("http://localhost/partner/orders", "/admin/partners"),
    ("http://localhost/orders?from=/partner", "http://localhost/orders?from=/partner"),
])
def test_back_from_partner_page(both: BothSides, referrer: str, place: str) -> None:
    def act(browser: Visitor, ids: dict[str, int]) -> None:
        _switch(browser, ids, "hong")
        browser.post("/switch-back", {"Referer": referrer})

    assert both(_people, act)[-1].goes_to == place


def test_admin_gone_while_away(both: BothSides, monkeypatch: Any) -> None:
    """돌아갈 관리자를 찾지 못하면 로그아웃 주소로 보낸다."""
    def act(browser: Visitor, ids: dict[str, int]) -> None:
        _switch(browser, ids, "hong")
        with monkeypatch.context() as patch:
            for place in (old_routes, new_session):
                patch.setattr(place, "get_user_by_id", lambda _user_id: None)
            browser.post("/switch-back")

    page = both(_people, act)[-1]
    assert page.goes_to == "/logout"
    assert page.notices[-1] == ("error", "원래 관리자 정보를 찾을 수 없습니다. 로그인해 주세요.")
    assert page.login["username"] == "hong"
