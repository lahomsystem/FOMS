"""사용자 저장과 팀 기본 메뉴 저장이 거절되는 갈래가 옛 코드와 새 코드에서 같은지 견준다."""

from __future__ import annotations

from typing import Any

import pytest

import foms.web.auth.team_menus as old_team_menus
from foms.services.common import menu_choice
from foms.services.common.menu_choice import MENU_IDS, MenuChoiceError
from tests.domains.test_company_admin_same_as_old import LIST, NEW_PASSWORD, _form, _maker
from tests.support import company_admin_people as people
from tests.support.company_admin_compare import Both, ask_both

_SAVE = "/admin/team-menus/save"
_RETIRED = "554075"
_ROOM_ADDRESS = f"https://desk.channel.io/#/channels/1/team_chats/groups/{_RETIRED}"


@pytest.fixture
def ask(app, monkeypatch):
    """관리자로 두 코드에 같은 요청을 한다."""
    def send(method: str, url: str, form: dict[str, Any] | None = None, **sent: Any) -> Both:
        both = ask_both(app, monkeypatch, send.boss, method, url, form, **sent)
        assert both.new == both.old
        return both

    send.boss = people.add_admin()
    yield send
    menu_choice.clear_cache()


@pytest.mark.parametrize("change", [
    {"channel_drawing_group_id": _RETIRED},
    {"channel_drawing_group_id": _ROOM_ADDRESS, "username": "maker_two"},
    {"channel_drawing_group_id": f" {_RETIRED} ", "new_password": NEW_PASSWORD, "name": "저장되면안됨"},
], ids=["number", "address_and_rename", "with_password"])
def test_closed_room_is_refused(ask, change):
    user_id = _maker()
    both = ask("POST", f"{LIST}/edit/{user_id}", _form(user_id, **change))
    assert both.new.status == 200
    assert "폐기된 채널톡 그룹입니다: 554075" in both.new.page["text"]
    row = next(row for row in both.new.rows["users"] if row["id"] == user_id)
    assert (row["username"], row["password"], row["channel_drawing_group_id"]) == ("maker", "그 밖의 해시", None)


@pytest.mark.parametrize("status", [409, 400])
@pytest.mark.parametrize("by_json", [False, True], ids=["form", "json"])
def test_refusal_while_saving_team_menus(ask, monkeypatch, status, by_json):
    def refuse(*_args: Any, **_kwargs: Any) -> None:
        raise MenuChoiceError("그사이 다른 사람이 저장했습니다.", status)

    monkeypatch.setattr(old_team_menus, "save_team_defaults", refuse)
    monkeypatch.setattr(menu_choice, "save_team_defaults", refuse)
    form = {"team": "SALES", "base_version": "0", "menu": list(MENU_IDS[:4])}
    sent = {"json": {"team": "SALES", "base_version": 0, "menus": form["menu"]}} if by_json else {}
    both = ask("POST", _SAVE, None if by_json else form, **sent)
    assert both.new.status == status
    assert not both.new.rows["system_settings"] and not both.new.rows["security_logs"]
