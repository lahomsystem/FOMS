"""관리자 홈 · 미등록 초안 · 팀 기본 메뉴의 요청마다 새 코드가 옛 코드와 같은 답을 주고 같은 줄을 남기는지 본다."""
from __future__ import annotations

from typing import Any

import pytest

from db import db_session
from foms.services.common import menu_choice
from foms.services.common.menu_choice import MENU_IDS
from models import User
from tests.support import company_admin_people as people
from tests.support.company_admin_compare import Both, ask_both, code
from tests.support.session_pin_login import login_pinned

DRAFTS = "/admin/sent-unregistered-drafts"
TEAMS = "/admin/team-menus"
SAVE = f"{TEAMS}/save"


@pytest.fixture
def ask(app, monkeypatch):
    """관리자로 두 코드에 같은 요청을 한다. 관리자는 ``ask.boss`` 다."""
    def send(method: str, url: str, form: dict[str, Any] | None = None, **sent: Any) -> Both:
        both = ask_both(app, monkeypatch, send.boss, method, url, form, **sent)
        assert both.new == both.old
        return both

    send.boss = people.add_admin()
    yield send
    menu_choice.clear_cache()


def _logs(both: Both) -> list[str]:
    return [row["action"] for row in both.new.rows["security_logs"]]


def _settings(both: Both) -> list[Any]:
    return both.new.rows["system_settings"]


# --- 관리자 홈 ----------------------------------------------------------------


def test_home_keeps_every_link_and_drops_only_the_menu_tab(app, monkeypatch):
    both = ask_both(app, monkeypatch, people.add_admin(), "GET", "/admin")
    old, new = both.old.page, both.new.page
    assert (both.old.status, both.new.status) == (200, 200)
    assert set(old["links"]) - set(new["links"]) <= {"#menu", "#home"} and not set(new["links"]) - set(old["links"])
    gone = set(old["forms"]) - set(new["forms"])
    assert gone <= {("/admin/update_menu", "post")}
    assert "메뉴 관리" in old["text"] and "메뉴 관리" not in new["text"]
    assert "ChannelTalk Pilot 지표" in new["text"]


def test_menu_tab_address_is_still_answered_by_the_old_code(app):
    """새 화면에서 탭은 뺐지만 옛 주소는 옛 코드가 계속 받는다."""
    from foms.areas.company_admin.routes import NEW_VIEWS

    assert "admin.update_menu" in app.view_functions and "admin.update_menu" not in NEW_VIEWS


# --- 미등록 초안 --------------------------------------------------------------


def test_drafts_page_shows_only_sent_ones_newest_send_first(ask):
    writer = people.add_person("writer")
    people.add_draft(writer, "late", history=people.sent_at("2026-12-03T00:00:00+00:00"), data={"customer_name": " 늦은손님 "})
    people.add_draft(writer, "early", data={"customer_name": "이른손님", "phone": 1012345678})
    people.add_draft(people.add_person("no_name", name=""), "blank", data={"customer_name": "  "})
    people.add_draft(writer, "odd", data=["목록"])
    people.add_draft(writer, "failed", data={"customer_name": "실패손님"},
                     history={"alimtalk_measurement": {"error": "balance", "message_id": None}})
    people.add_registered_draft(writer, "registered")
    page = ask("GET", DRAFTS).new.page
    text = page["text"]
    assert text.index("늦은손님") < text.index("이른손님") and "실패손님" not in text and "(이름 없음)" in text
    assert len([form for form in page["forms"] if "/discard" in form[0]]) == 4


def test_drafts_page_when_there_is_none(ask):
    assert ask("GET", DRAFTS).new.status == 200


def test_drafts_page_says_when_the_limit_is_reached(app, monkeypatch):
    from foms.areas.company_admin.service import drafts
    from foms.web.admin import sent_unregistered_drafts as old

    boss = people.add_admin()
    people.add_draft(boss, "one", data={"customer_name": "먼저"})
    people.add_draft(boss, "two", data={"customer_name": "나중"})
    for limit in (1, 2, 3):
        monkeypatch.setattr(drafts, "_LIMIT", limit)
        monkeypatch.setattr(old, "_LIMIT", limit)
        both = ask_both(app, monkeypatch, boss, "GET", DRAFTS)
        assert both.new == both.old
        assert ("먼저" in both.new.page["text"]) is (limit > 1)


@pytest.mark.parametrize("name", ["가짜고객", "  ", None])
def test_discard_deletes_the_draft_and_leaves_a_log(ask, name):
    writer = people.add_person("writer")
    keep, gone = people.add_draft(writer, "keep"), people.add_draft(writer, "gone", data={"customer_name": name})
    both = ask("POST", f"{DRAFTS}/{gone}/discard")
    assert [row["id"] for row in both.new.rows["order_drafts"]] == [keep]
    assert both.new.location == DRAFTS and "ORDER_DRAFT_DISCARDED" in _logs(both)
    assert both.new.notices == [("success", f"{(name or '').strip() or '이름 없음'} 고객 초안을 버렸습니다.")]


def test_discard_queues_the_attached_files_for_removal(ask):
    writer = people.add_person("writer")
    mine, others = f"order-drafts/{writer}/files/a.jpg", "orders/1/kept.jpg"
    draft = people.add_draft(writer, "files", data={
        "customer_name": "가짜고객", "items": [{"attachments": [{"tmp_key": mine}, {"tmp_key": others}]}]})
    both = ask("POST", f"{DRAFTS}/{draft}/discard")
    assert [row["payload"]["object_key"] for row in both.new.rows["domain_side_effect_outbox"]] == [mine]


def test_registered_or_missing_draft_is_not_discarded(ask):
    registered = people.add_registered_draft(people.add_person("writer"), "registered")
    for draft in (registered, 9999):
        both = ask("POST", f"{DRAFTS}/{draft}/discard")
        assert both.new.notices[0][0] == "warning" and len(both.new.rows["order_drafts"]) == 1
        assert "ORDER_DRAFT_DISCARDED" not in _logs(both)


# --- 팀 기본 메뉴 -------------------------------------------------------------


def _team_people() -> None:
    people.add_person("plain")
    people.add_person("chooser", menu_choice={"add": [], "remove": ["trash"]})
    people.add_person("off", is_active=False)
    people.add_waiting("waiting", team="SALES")
    people.add_person("fixer", team="CONSTRUCTION", menu_choice={"add": ["as"], "remove": []})
    people.add_person("nowhere", team=None)
    people.add_partner()


@pytest.mark.parametrize("query", ["", "?saved=SALES", "?saved=_NONE", "?saved=NOPE"])
def test_team_page(ask, query):
    _team_people()
    text = ask("GET", TEAMS + query).new.page["text"]
    assert ("기본 메뉴를 저장했습니다" in text) is (query not in ("", "?saved=NOPE"))


SALES = {"team": "SALES", "base_version": "0", "menu": list(MENU_IDS[:4])}

SAVES = {
    "four_rows": {},
    "all_rows": {"menu": list(MENU_IDS)},
    "blank_around_team": {"team": " SALES "},
    "locked_and_unknown_rows": {"team": "CONSTRUCTION", "menu": [*MENU_IDS, "no_such_menu"]},
    "no_team": {"team": "_NONE"},
}


@pytest.mark.parametrize("case", SAVES)
def test_team_save(ask, case):
    _team_people()
    form = {**SALES, **SAVES[case]}
    both = ask("POST", SAVE, form)
    team = form["team"].strip()
    assert both.new.status == 302 and both.new.location == f"{TEAMS}?saved={team}#team-{team}"
    assert len(_settings(both)) == 1


@pytest.mark.parametrize("case", SAVES)
def test_team_save_by_json(ask, case):
    _team_people()
    form = {**SALES, **SAVES[case]}
    both = ask("POST", SAVE, json={"team": form["team"], "base_version": 0, "menus": form["menu"]})
    assert both.new.page["success"] and both.new.page["data"]["version"] == 1


def test_saving_the_same_rows_again_leaves_no_second_log(app, monkeypatch, ask):
    client = app.test_client()
    login_pinned(client, db_session.get(User, ask.boss))
    with code(monkeypatch, "old"):
        assert client.post(SAVE, data=SALES).status_code == 302
    both = ask("POST", SAVE, {**SALES, "base_version": "1"})
    assert _logs(both).count("TEAM_MENU_UPDATE") == 1
    assert ask("POST", SAVE, {**SALES, "base_version": "0"}).new.status == 409


BAD_SAVES = {
    "unknown_team": ({"team": "NOPE"}, 302, 400),
    "empty_team": ({"team": ""}, 302, 400),
    "old_version": ({"base_version": "7"}, 409, 409),
    "odd_version": ({"base_version": "x"}, 409, 409),
    "no_rows": ({"menu": []}, 400, 400),
    "only_unknown_rows": ({"menu": ["nope"]}, 400, 400),
    "only_as_for_construction": ({"team": "CONSTRUCTION", "menu": ["as"]}, 400, 400),
}


@pytest.mark.parametrize("case", BAD_SAVES)
def test_team_save_refuses(ask, case):
    _team_people()
    change, by_form, by_json = BAD_SAVES[case]
    form = {**SALES, **change}
    answers = [ask("POST", SAVE, form), ask("POST", SAVE, json={**form, "menus": form["menu"]})]
    assert [both.new.status for both in answers] == [by_form, by_json]
    assert not any(_settings(both) for both in answers)


@pytest.mark.parametrize("body", [{}, {"team": "SALES", "base_version": 0, "menus": "dashboard"},
                                  {"team": "SALES", "base_version": 0, "menus": [1, None, MENU_IDS[0]]},
                                  {"team": "SALES", "base_version": 0, "menus": {"a": 1}}, {"team": 7}])
def test_team_save_with_odd_json(ask, body):
    ask("POST", SAVE, json=body)


def test_team_save_with_broken_json(ask):
    assert ask("POST", SAVE, content_type="application/json").new.status == 400


@pytest.mark.parametrize(("person", "status"), [
    ({"name": "숨긴이"}, 400),
    ({"name": ""}, 400),
    ({"team": "CS"}, 302),
    ({"is_active": False}, 302),
    ({"approval_status": "PENDING"}, 302),
    ({"menu_choice": {"add": [MENU_IDS[3]], "remove": [MENU_IDS[0]]}}, 302),
])
def test_nobody_is_left_without_a_menu(ask, person, status):
    """남긴 줄 하나를 스스로 뺀 사람이 있으면 저장하지 않는다."""
    people.add_person("hidden_one", **{"menu_choice": {"add": [], "remove": [MENU_IDS[0]]}, **person})
    assert ask("POST", SAVE, {**SALES, "menu": [MENU_IDS[0]]}).new.status == status


def test_partner_account_does_not_block_the_save(ask):
    partner = db_session.get(User, people.add_partner())
    partner.team, partner.menu_choice = "SALES", {"add": [], "remove": [MENU_IDS[0]]}
    db_session.commit()
    assert ask("POST", SAVE, {**SALES, "menu": [MENU_IDS[0]]}).new.status == 302


@pytest.mark.parametrize(("method", "url"), [("GET", "/admin"), ("GET", DRAFTS), ("POST", f"{DRAFTS}/1/discard"), ("GET", TEAMS), ("POST", SAVE)])
def test_only_admins_get_in(app, monkeypatch, method, url):
    for role in ("MANAGER", "STAFF", "VIEWER"):
        both = ask_both(app, monkeypatch, people.add_person(role.lower() + method, role=role), method, url)
        assert both.new == both.old and both.new.status == 302
