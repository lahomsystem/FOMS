"""사용자 관리의 요청마다 새 코드가 옛 코드와 같은 답을 주고 같은 줄을 남기는지 본다."""
from __future__ import annotations

from typing import Any

import pytest

from db import db_session
from models import User
from tests.support import company_admin_people as people
from tests.support.company_admin_compare import Both, ask_both, code
from tests.support.session_pin_login import login_pinned

NEW_PASSWORD = "Zyxwvu98"
LIST = "/admin/users"


@pytest.fixture
def ask(app, monkeypatch):
    """관리자로 두 코드에 같은 요청을 한다. 관리자는 ``ask.boss`` 다."""
    def send(method: str, url: str, form: dict[str, Any] | None = None) -> Both:
        both = ask_both(app, monkeypatch, send.boss, method, url, form)
        assert both.new == both.old
        return both

    send.boss = people.add_admin()
    return send


def _texts(both: Both) -> list[str]:
    return [text for _kind, text in both.new.notices]


def _saved(both: Both, user_id: int) -> dict[str, Any]:
    return next(row for row in both.new.rows["users"] if row["id"] == user_id)


def _actions(both: Both) -> list[str]:
    return [row["action"] for row in both.new.rows["security_logs"]]


# --- 목록 ---------------------------------------------------------------------


def _everyone() -> None:
    people.add_person("maker", team="PRODUCTION", production_parts=["cut", "edge"], production_part="cut",
                      production_lead=True, production_factory=2)
    people.add_person("maker1", team="PRODUCTION")
    people.add_person("fixer", team="CONSTRUCTION", as_installer=True)
    people.add_person("gone", is_active=False)
    people.add_person("old_style", is_legacy=True)
    people.add_person("nowhere", team=None)
    people.add_person("odd_team", team="NO_SUCH_TEAM")
    people.add_person("odd_factory", team="SALES", production_factory=2)
    people.add_partner()
    people.add_waiting()
    people.add_waiting("asleep", is_active=False)
    people.add_reset_request(people.add_person("forgot"))
    people.add_reset_request(people.add_person("forgot2"), "forgot2")


@pytest.mark.parametrize("query", ["", "?policy=legacy", "?policy=other"])
def test_list_page(ask, query):
    _everyone()
    ids = {user.username: user.id for user in db_session.query(User)}
    links = ask("GET", LIST + query).new.page["links"]
    assert (f"{LIST}/edit/{ids['maker']}" in links) is (query != "?policy=legacy")
    assert f"{LIST}/edit/{ids['old_style']}" in links and f"{LIST}/edit/{ids['gone']}" not in links


def test_list_page_with_only_the_admin(ask):
    assert ask("GET", LIST).new.status == 200


# --- 추가 ---------------------------------------------------------------------

ADD = {"username": "fresh", "password": people.PASSWORD, "name": " 새사람 ", "role": "STAFF", "team": "SALES"}

ADDS = {
    "sales": {},
    "no_team": {"team": ""},
    "blank_name": {"name": "  "},
    "production": {"team": "PRODUCTION", "production_parts": ["edge", "cut"], "production_lead": "on", "production_factory": "2",
                   "production_pen_fields": "1", "production_pen_write": "on", "production_pen_first": "on", "production_lang": "en"},
    "old_part_field": {"team": "PRODUCTION", "production_part": "cut", "production_factory": "1"},
    "production_only_fields_elsewhere": {"production_parts": ["cut"], "production_lead": "on", "production_factory": "2",
                                         "production_pen_write": "on", "as_installer": "on"},
    "construction": {"team": "CONSTRUCTION", "as_installer": "on"},
    "admin_with_pen": {"role": "ADMIN", "production_pen_write": "on"},
}


@pytest.mark.parametrize("case", ADDS)
def test_add_saves(ask, case):
    both = ask("POST", f"{LIST}/add", {**ADD, **ADDS[case]})
    assert both.new.status == 302 and _texts(both) == ["사용자가 성공적으로 추가되었습니다."]
    row = next(row for row in both.new.rows["users"] if row["username"] == "fresh")
    assert row["password"] == f"해시({people.PASSWORD})"


BAD_ADDS = {
    "no_username": ({"username": ""}, "모든 필수 입력 필드를 입력해주세요."),
    "no_password": ({"password": ""}, "모든 필수 입력 필드를 입력해주세요."),
    "no_role": ({"role": ""}, "모든 필수 입력 필드를 입력해주세요."),
    "short_password": ({"password": "ab1"}, "비밀번호는 8자 이상이어야 합니다."),
    "letters_only": ({"password": "abcdefghij"}, None),
    "taken": ({"username": "boss"}, "이미 사용 중인 아이디입니다."),
    "taken_and_bad_role": ({"username": "boss", "role": "KING"}, "이미 사용 중인 아이디입니다."),
    "bad_role": ({"role": "KING"}, "유효하지 않은 역할입니다."),
    "partner_role": ({"role": "PARTNER"}, "유효하지 않은 역할입니다."),
    "bad_part": ({"team": "PRODUCTION", "production_parts": ["cook"]}, None),
    "bad_factory": ({"team": "PRODUCTION", "production_factory": "9"}, None),
}


@pytest.mark.parametrize("case", BAD_ADDS)
def test_add_refuses(ask, case):
    change, message = BAD_ADDS[case]
    both = ask("POST", f"{LIST}/add", {**ADD, **change})
    assert both.new.status == 200 and len(both.new.rows["users"]) == 1
    assert message is None or message in both.new.page["text"]


def test_add_page(ask):
    assert ask("GET", f"{LIST}/add").new.status == 200


# --- 수정 ---------------------------------------------------------------------


def _form(user_id: int, **change: Any) -> dict[str, Any]:
    user = db_session.get(User, user_id)
    form = {"username": user.username, "name": user.name, "role": user.role, "team": user.team or "", "is_active": "on"}
    return {key: value for key, value in {**form, **change}.items() if value is not None}


def _maker(**fields: Any) -> int:
    return people.add_person("maker", **{"team": "PRODUCTION", "production_parts": ["cut"], "production_part": "cut",
                                         "production_lead": True, "production_pen_write": True, "production_lang": "en", **fields})


EDITS = {
    "nothing": {},
    "name": {"name": "고친이름"},
    "blank_name": {"name": " "},
    "username": {"username": "maker_two"},
    "blank_username": {"username": ""},
    "role_and_team": {"role": "MANAGER", "team": "CS"},
    "no_team": {"team": ""},
    "turn_off": {"is_active": None},
    "password": {"new_password": NEW_PASSWORD},
    "parts": {"production_parts": ["edge", "assemble"], "production_factory": "2"},
    "old_part_field": {"production_part": "edge"},
    "lead_kept": {"production_lead": "on"},
    "pens_shown_and_off": {"production_pen_fields": "1"},
    "pens_shown_and_first": {"production_pen_fields": "1", "production_pen_first": "on"},
    "korean": {"production_lang": "ko"},
    "odd_lang": {"production_lang": "fr"},
    "sender_phone": {"sender_phone": "02-0000-1234"},
    "room_number": {"channel_drawing_group_id": "567922"},
    "room_address": {"channel_drawing_group_id": "https://desk.channel.io/#/channels/1/team_chats/groups/567922"},
    "notifications_all_off": {"notif_form_present": "1"},
    "notifications_unknown": {"notif_form_present": "1", "notif_on": ["no_such_item"]},
    "menu": {"menu_form_present": "1", "menu_on": ["production", "no_such_menu", "shipment"]},
    "menu_and_team": {"menu_form_present": "1", "menu_on": ["production"], "team": "CS"},
}


@pytest.mark.parametrize("case", EDITS)
def test_edit_saves(ask, case):
    user_id = _maker()
    both = ask("POST", f"{LIST}/edit/{user_id}", _form(user_id, **EDITS[case]))
    assert both.new.status == 302 and "사용자 정보가 성공적으로 업데이트되었습니다." in _texts(both)
    assert "USER_UPDATE" in _actions(both)
    assert ("USER_PASSWORD_RESET" in _actions(both)) is (case == "password")


BAD_EDITS = {
    "no_role": {"role": ""},
    "bad_role": {"role": "KING"},
    "bad_part": {"production_parts": ["cook"]},
    "bad_factory": {"production_factory": "9"},
    "no_menu_left": {"menu_form_present": "1"},
    "short_username": {"username": "m"},
    "long_username": {"username": "m" * 65},
    "taken_username": {"username": "boss"},
    "weak_password": {"new_password": "abc", "name": "저장되면안됨"},
    "weak_password_after_rename": {"new_password": "abc", "username": "maker_two"},
    "bad_room": {"channel_drawing_group_id": "우리 방", "name": "저장되면안됨"},
    "bad_room_after_password": {"channel_drawing_group_id": "우리 방", "new_password": NEW_PASSWORD},
    "bad_room_after_rename": {"channel_drawing_group_id": "우리 방", "username": "maker_two"},
    "two_rooms": {"channel_drawing_group_id": "https://desk.channel.io/#/channels/1/user_chats/567922"},
}


@pytest.mark.parametrize("case", BAD_EDITS)
def test_edit_refuses(ask, case):
    user_id = _maker()
    both = ask("POST", f"{LIST}/edit/{user_id}", _form(user_id, **BAD_EDITS[case]))
    assert both.new.status == 200 and "USER_UPDATE" not in _actions(both)
    row = _saved(both, user_id)
    assert (row["username"], row["name"], row["password"]) == ("maker", "maker 가짜", "그 밖의 해시")


def test_edit_name_lengths_at_the_edge(ask):
    user_id = _maker()
    for username in ("mm", "m" * 64):
        assert ask("POST", f"{LIST}/edit/{user_id}", _form(user_id, username=username)).new.status == 302


def test_edit_oneself_changes_the_name_in_the_session(ask):
    both = ask("POST", f"{LIST}/edit/{ask.boss}", _form(ask.boss, username="chief"))
    assert both.new.session_username == "chief"


def test_edit_oneself_refused_after_rename_keeps_what_the_old_code_left(ask):
    both = ask("POST", f"{LIST}/edit/{ask.boss}", _form(ask.boss, username="chief", new_password="abc"))
    assert both.new.status == 200 and _saved(both, ask.boss)["username"] == "boss"


def test_edit_another_leaves_the_session_name(ask):
    user_id = _maker()
    assert ask("POST", f"{LIST}/edit/{user_id}", _form(user_id, username="maker_two")).new.session_username != "maker_two"


def test_last_admin_keeps_the_role(ask):
    both = ask("POST", f"{LIST}/edit/{ask.boss}", _form(ask.boss, role="STAFF"))
    assert _texts(both) == ["마지막 관리자의 역할은 변경할 수 없습니다."]
    assert _saved(both, ask.boss)["role"] == "ADMIN"


def test_admin_role_can_go_when_another_admin_is_left(ask):
    second = people.add_admin("second")
    assert _saved(ask("POST", f"{LIST}/edit/{second}", _form(second, role="STAFF")), second)["role"] == "STAFF"


def test_last_admin_cannot_turn_off_a_guarded_notification(ask):
    both = ask("POST", f"{LIST}/edit/{ask.boss}", _form(ask.boss, notif_form_present="1", name="저장되면안됨"))
    assert both.new.status == 200 and _saved(both, ask.boss)["name"] == "boss 가짜"


@pytest.mark.parametrize("change", [{}, {"new_password": "abc"}, {"new_password": NEW_PASSWORD}, {"is_active": None}])
def test_turning_on_an_old_style_account(ask, change):
    user_id = people.add_person("sleeper", is_legacy=True, is_active=False)
    both = ask("POST", f"{LIST}/edit/{user_id}", _form(user_id, **change))
    assert _saved(both, user_id)["is_active"] in ((True, 1) if change.get("new_password") == NEW_PASSWORD else (False, 0))


def test_turning_on_a_strong_account(ask):
    user_id = people.add_person("sleeper", is_active=False)
    assert _saved(ask("POST", f"{LIST}/edit/{user_id}", _form(user_id)), user_id)["is_active"]


@pytest.mark.parametrize("held", [0, 2])
def test_moving_factory_tells_about_drawings_in_progress(ask, held):
    user_id = _maker()
    people.add_held_marks(user_id, count=held)
    both = ask("POST", f"{LIST}/edit/{user_id}", _form(user_id, production_factory="2"))
    assert any("작업 중인 장이 2장 있어요" in text for text in _texts(both)) is (held == 2)


def test_team_change_clears_the_picked_menu(ask):
    user_id = _maker(menu_choice={"add": ["settlement"], "remove": []})
    both = ask("POST", f"{LIST}/edit/{user_id}", _form(user_id, team="CS", menu_form_present="1"))
    assert "팀이 바뀌어 따로 고른 메뉴를 지웠습니다. 새 팀 기본 메뉴를 따릅니다." in _texts(both)
    assert _saved(both, user_id)["menu_choice"] is None


def test_empty_text_team_is_the_same_as_no_team(ask):
    user_id = people.add_person("blank_team", team="")
    both = ask("POST", f"{LIST}/edit/{user_id}", _form(user_id))
    assert _saved(both, user_id)["session_version"] == 0


@pytest.mark.parametrize("fields", [
    {}, {"team": "PRODUCTION", "production_parts": ["cut"], "production_factory": 2, "production_lead": True},
    {"team": "CONSTRUCTION", "as_installer": True}, {"team": None, "is_active": False}, {"role": "ADMIN"},
    {"menu_choice": {"add": ["settlement"], "remove": ["production"]}, "notification_off": ["no_such_item"]},
    {"sender_phone": "0200001234", "channel_drawing_group_id": "567922"},
])
def test_edit_page(ask, fields):
    user_id = people.add_person("someone", **fields)
    assert ask("GET", f"{LIST}/edit/{user_id}").new.status == 200


@pytest.mark.parametrize("switch", ["FOMS_PRODUCTION_PEN_RECORD", "FOMS_PRODUCTION_LANG"])
def test_pages_with_a_production_switch_on(ask, monkeypatch, switch):
    monkeypatch.setenv(switch, "on")
    user_id = _maker()
    assert ask("GET", f"{LIST}/edit/{user_id}").new.status == 200
    assert ask("GET", f"{LIST}/add").new.status == 200


def test_edit_page_of_the_last_admin(ask):
    assert ask("GET", f"{LIST}/edit/{ask.boss}").new.status == 200


@pytest.mark.parametrize("method", ["GET", "POST"])
def test_partner_account_goes_to_the_partner_page(ask, method):
    user_id = people.add_partner()
    both = ask(method, f"{LIST}/edit/{user_id}", _form(user_id, name="저장되면안됨") if method == "POST" else None)
    assert both.new.location.endswith("/admin/partners") and _saved(both, user_id)["name"] == "partner_kim 가짜"


@pytest.mark.parametrize("method", ["GET", "POST"])
def test_edit_someone_who_is_not_there(ask, method):
    assert _texts(ask(method, f"{LIST}/edit/9999")) == ["사용자를 찾을 수 없습니다."]


# --- 삭제 · 승인 · 거절 · 재설정 ------------------------------------------------


def test_delete_turns_the_account_off(ask):
    user_id = _maker()
    people.add_held_marks(user_id)
    both = ask("POST", f"{LIST}/delete/{user_id}")
    row = _saved(both, user_id)
    assert not row["is_active"] and row["username"].startswith("deleted_") and _actions(both)[-1] == "USER_DEACTIVATE"


def test_delete_a_blocked_account_still_turns_it_off(ask):
    user_id = _maker()
    people.add_order_assignment(user_id)
    assert not _saved(ask("POST", f"{LIST}/delete/{user_id}"), user_id)["is_active"]


def test_delete_refuses_oneself_and_the_missing(ask):
    people.add_admin("second")
    assert _texts(ask("POST", f"{LIST}/delete/{ask.boss}")) == ["자신의 계정은 삭제할 수 없습니다."]
    assert _texts(ask("POST", f"{LIST}/delete/9999")) == ["사용자를 찾을 수 없습니다."]


def test_delete_another_admin(ask):
    second = people.add_admin("second")
    assert not _saved(ask("POST", f"{LIST}/delete/{second}"), second)["is_active"]


APPROVALS = {
    "nothing_sent": {},
    "sales": {"role": "STAFF", "team": "SALES"},
    "production": {"role": "STAFF", "team": "PRODUCTION", "production_parts": ["cut", "edge"], "production_lead": "on",
                   "production_pen_write": "on"},
    "construction": {"role": "STAFF", "team": "CONSTRUCTION", "as_installer": "on"},
    "admin": {"role": "ADMIN", "team": "CS"},
}


@pytest.mark.parametrize("case", APPROVALS)
def test_approve(ask, case):
    user_id = people.add_waiting()
    both = ask("POST", f"{LIST}/approve/{user_id}", APPROVALS[case])
    assert _saved(both, user_id)["approval_status"] == "ACTIVE" and _actions(both)[-1] == "USER_APPROVE"


@pytest.mark.parametrize("form", [{"role": "KING"}, {"role": "PARTNER"}, {"team": "NO_SUCH_TEAM"},
                                  {"team": "PRODUCTION", "production_parts": ["cook"]}])
def test_approve_refuses(ask, form):
    user_id = people.add_waiting()
    assert _saved(ask("POST", f"{LIST}/approve/{user_id}", form), user_id)["approval_status"] == "PENDING"


@pytest.mark.parametrize("action", ["approve", "reject"])
def test_only_waiting_people_are_approved_or_rejected(ask, action):
    user_id = _maker()
    for target in (user_id, 9999):
        both = ask("POST", f"{LIST}/{action}/{target}", {"role": "ADMIN"})
        assert _texts(both) == ["승인 대기 상태의 사용자가 아닙니다."] and _saved(both, user_id)["role"] == "STAFF"


def test_reject_removes_the_row(ask):
    user_id = people.add_waiting()
    assert user_id not in [row["id"] for row in ask("POST", f"{LIST}/reject/{user_id}").new.rows["users"]]


def test_reject_refuses_when_something_cannot_be_detached(ask):
    user_id = people.add_waiting()
    people.add_order_assignment(user_id)
    both = ask("POST", f"{LIST}/reject/{user_id}")
    assert both.new.notices[0][0] == "error" and _saved(both, user_id)["approval_status"] == "PENDING"


@pytest.mark.parametrize(("action", "status"), [("done", "DONE"), ("dismiss", "DISMISSED"), ("other", "PENDING"), ("", "PENDING")])
def test_close_a_reset_request(ask, action, status):
    request_id = people.add_reset_request(people.add_person("forgot"))
    both = ask("POST", f"/admin/password-reset/{request_id}/handle", {"action": action})
    assert [row["status"] for row in both.new.rows["password_reset_requests"]] == [status]


def test_close_a_reset_request_only_once(ask):
    request_id = people.add_reset_request(people.add_person("forgot"))
    row = db_session.get(people.PasswordResetRequest, request_id)
    row.status = "DONE"
    db_session.commit()
    for target in (request_id, 9999):
        both = ask("POST", f"/admin/password-reset/{target}/handle", {"action": "dismiss"})
        assert _texts(both) == ["대기 중인 재설정 요청이 아닙니다."]


def test_each_side_really_runs_its_own_code(app, monkeypatch):
    """새 코드를 켰을 때만 새 화면 파일을 싣는다. 이것이 깨지면 위의 견주기가 같은 코드를 두 번 부른 것이다."""
    client = app.test_client()
    login_pinned(client, db_session.get(User, people.add_admin()))
    pages = {}
    for side in ("old", "new"):
        with code(monkeypatch, side):
            pages[side] = client.get("/admin/users").get_data(as_text=True)
    assert "user-list-mobile.css" in pages["old"] and "user-list-mobile.css" not in pages["new"]
