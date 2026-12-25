"""나누어 옮긴 함수를 옛 함수와 나란히 불러, 같은 것을 넣으면 같은 것이 나오는지 본다."""
from __future__ import annotations

import itertools
from types import SimpleNamespace

import pytest
from werkzeug.datastructures import MultiDict

from db import db_session
from foms.areas.company_admin.service import menu_choice_form as new_menu
from foms.areas.company_admin.service import user_form
from foms.areas.company_admin.service.outcome import Refusal
from foms.areas.company_admin.service.user_audit import AUDITED_FIELDS, describe_change, snapshot
from foms.areas.company_admin.service.user_pages import team_line_label
from foms.areas.company_admin.service.user_save import held_marks_note
from foms.services.common.menu_choice import MENU_IDS
from foms.web.auth import TEAMS
from foms.web.auth import menu_choice_form as old_menu
from foms.web.auth import routes as old
from models import User
from tests.support import company_admin_people as people

PLAIN = {
    "id": 3, "username": "worker", "name": "가짜", "role": "STAFF", "team": None, "is_active": True, "sender_phone": None,
    "channel_drawing_group_id": None, "production_part": None, "production_parts": None, "production_lead": None,
    "production_factory": None, "production_pen_write": None, "production_pen_first": None, "production_lang": None,
    "as_installer": None, "notification_off": None, "menu_choice": None, "partner_org_id": None,
}
#: 사람마다 PLAIN 에서 다른 칸
PEOPLE = [
    {},
    {"team": "", "sender_phone": "", "production_lead": False, "as_installer": False, "production_pen_write": False},
    {"team": "PRODUCTION", "production_parts": ["cut", "edge"], "production_part": "cut", "production_lead": True},
    {"team": "PRODUCTION", "production_part": "cut", "production_factory": 2, "production_lang": "en"},
    {"team": "PRODUCTION", "production_factory": 1, "production_pen_write": True, "production_pen_first": True},
    {"team": "SALES", "production_parts": ["cut"], "production_factory": 2, "as_installer": True},
    {"team": "CONSTRUCTION", "as_installer": True, "menu_choice": {"add": ["as"], "remove": ["dashboard"]}},
    {"team": "CONSTRUCTION", "menu_choice": {"add": ["as", "history"], "remove": []}},
    {"team": "CS", "role": "MANAGER", "menu_choice": {"add": [], "remove": list(MENU_IDS[:2])}, "sender_phone": "0212345678"},
    {"role": "ADMIN", "is_active": False, "username": "boss", "channel_drawing_group_id": "12345", "notification_off": ["없는 이름"]},
    {"team": "모르는팀", "menu_choice": {"add": list(MENU_IDS), "remove": []}},
]


def _person(number: int) -> SimpleNamespace:
    return SimpleNamespace(**{**PLAIN, **PEOPLE[number]})


EVERYONE = range(len(PEOPLE))


@pytest.mark.parametrize("number", EVERYONE)
def test_values_read_from_one_person(app, number):
    person = _person(number)
    assert AUDITED_FIELDS == old._AUDITED_USER_FIELDS
    assert snapshot(person) == old._user_audit_snapshot(person)
    assert team_line_label(person) == old._team_line_label(person)
    assert new_menu.stored_value(person) == old_menu.stored_value(person)
    assert new_menu.audit_text(person.menu_choice) == old_menu.audit_text(person.menu_choice)


@pytest.mark.parametrize(("before", "after"), list(itertools.product(EVERYONE, EVERYONE)))
def test_change_between_two_people(app, before, after):
    pair = snapshot(_person(before)), snapshot(_person(after))
    change = describe_change(*pair)
    old_words, old_values = old._user_change_summary(*pair), old._user_change_detail(*pair)
    assert ", ".join(change.words) == (old_words if isinstance(old_words, str) else ", ".join(old_words))
    assert change.values == old_values


#: 화면에서 켠 줄
PICKS = {
    "none": [], "all": list(MENU_IDS), "one": [MENU_IDS[0]], "as_only": ["as"], "half": list(MENU_IDS[::2]),
    "unknown": ["없는줄"], "but_first": list(MENU_IDS[1:]),
}


@pytest.mark.parametrize("pick", PICKS)
@pytest.mark.parametrize("role", ["ADMIN", "MANAGER", "STAFF", "VIEWER"])
@pytest.mark.parametrize("number", EVERYONE)
def test_menu_pick(app, number, role, pick):
    person = _person(number)
    form = MultiDict([("menu_form_present", "1"), *(("menu_on", one) for one in PICKS[pick])])
    with app.test_request_context():
        for team in dict.fromkeys([person.team or None, "CS"]):
            saving = {"role": role, "team": team, "is_active": True, "as_installer": person.as_installer}
            shown, value, problem, turned_on, team_changed = old_menu.menu_choice_from_form(form, person, **saving)
            try:
                got = new_menu.read_menu_pick(form, person, **saving)
            except Refusal as refusal:
                assert (str(refusal), refusal.menu_on) == (problem, turned_on)
            else:
                assert problem is None
                assert (got.is_shown, got.value, got.is_team_changed) == (shown, value, team_changed)


@pytest.mark.parametrize("pick", [None, *PICKS])
@pytest.mark.parametrize("number", EVERYONE)
def test_menu_rows_on_the_page(app, number, pick):
    person, chosen = _person(number), None if pick is None else frozenset(PICKS[pick])
    with app.test_request_context():
        assert new_menu.edit_context(person, TEAMS, chosen) == old_menu.edit_context(person, TEAMS, chosen)


FORMS = [
    {}, {"production_parts": ["cut", "edge"]}, {"production_part": "cut"}, {"production_part": ""}, {"production_parts": ["없는파트"]},
    {"production_lead": "on", "as_installer": "on"}, {"production_lead": "1", "as_installer": "1"},
    {"production_pen_fields": "1"}, {"production_pen_fields": "1", "production_pen_write": "on"}, {"production_pen_first": "on"},
    {"production_lang": "en"}, {"production_lang": "ko"}, {"production_lang": "xx"},
    {"production_factory": "2"}, {"production_factory": "1"}, {"production_factory": ""}, {"production_factory": "3"},
]


def _or_problem(read, *args):
    try:
        return read(*args)
    except (ValueError, Refusal) as error:
        return "못 읽음", str(error)


@pytest.mark.parametrize("team", [None, "PRODUCTION", "CONSTRUCTION", "SALES"])
@pytest.mark.parametrize("form", FORMS)
def test_work_fields(app, form, team):
    with app.test_request_context(method="POST", data=form):
        sent = MultiDict((key, one) for key, value in form.items() for one in (value if isinstance(value, list) else [value]))
        assert _or_problem(user_form.read_parts, sent, team) == _or_problem(old._production_parts_from_form, team)
        assert _or_problem(user_form.read_factory, sent, team) == _or_problem(old._production_factory_from_form, team)
        assert user_form.read_as_installer(sent, team) == old._as_installer_from_form(team)
        if "없는파트" not in str(form):
            assert user_form.read_work_fields(sent, team).is_lead == old._production_lead_from_form(team)
        for user in (None, _person(3), _person(4)):
            assert user_form.read_lang(sent, user) == old._production_lang_from_form(user)
            for role in ("ADMIN", "STAFF"):
                assert user_form.read_pen_flags(sent, team, role, user) == old._pen_flags_from_form(team, role, user)


@pytest.mark.parametrize("who", ["holder", "helper", "nobody"])
@pytest.mark.parametrize("factory", [1, 2])
def test_note_about_marks_still_held(app, who, factory):
    ids = {name: people.add_person(name, team="PRODUCTION") for name in ("holder", "helper", "nobody")}
    people.add_held_marks(ids["holder"], ids["helper"])
    user = db_session.get(User, ids[who])
    note = held_marks_note(db_session, user, factory)
    assert note == old._held_marks_note(db_session, user, factory)
    assert (note is None) == (who == "nobody")
