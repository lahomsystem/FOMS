"""메뉴 고르기: 같은 사람 · 같은 저장 값에 옛 코드와 새 코드가 같은 답을 내는가."""
from __future__ import annotations

from collections.abc import Iterator
from itertools import product
from types import ModuleType
from typing import Any

import pytest
from flask import g
from sqlalchemy import event

import foms.services.common.menu_choice as old
from foms.areas.frame import menu as new
from foms.areas.frame import menu_items as new_items
from foms.core.access import ROLES, TEAMS
from foms.persistence.main.db import db_session, engine
from models import SystemSetting, User

CHOICES: list[Any] = [None, {}, "깨짐", [], {"add": ["shipment", "dashboard"], "remove": ["history"]},
                      {"add": ["as", "없는줄"], "remove": ["as"]}, {"add": "as", "remove": None},
                      {"remove": list(old.MENU_IDS)}]
STORED: list[Any] = [None, {"v": 1, "teams": {"CS": {"hidden": ["as", "없는줄"]}, "CONSTRUCTION": {"hidden": []}}},
                     {"v": 1, "teams": {"CS": {"hidden": list(old.MENU_IDS)}, "모르는팀": {"hidden": []}, "SALES": 3}},
                     {"v": 2, "teams": {"CS": {"hidden": ["as"]}}}, {"v": 1, "teams": ["CS"]},
                     {"v": 1, "teams": {"CS": {"hidden": "as"}}}, ["깨짐"]]


@pytest.fixture(autouse=True)
def _forget() -> Iterator[None]:
    old.clear_cache()
    new.clear_cache()
    yield
    old.clear_cache()
    new.clear_cache()


def _users() -> Iterator[User]:
    teams = [*TEAMS, None, "옛팀", " CS "]
    for n, (role, team, choice) in enumerate(product([*ROLES, None], teams, CHOICES)):
        yield User(id=n + 1, username=f"u{n}", role=role, team=team, is_active=True, menu_choice=choice,
                   partner_org_id=None, as_installer=bool(n % 2))
    yield User(id=90001, username="partner", role="STAFF", team="CS", is_active=True, partner_org_id=7)


def _store(value: Any) -> None:
    db_session.query(SystemSetting).filter_by(setting_key=old.SETTINGS_KEY).delete()
    db_session.commit()
    if value is not None:
        db_session.add(SystemSetting(setting_key=old.SETTINGS_KEY, setting_value=value, version=3))
        db_session.commit()
    old.clear_cache()
    new.clear_cache()


def test_tables_are_the_same() -> None:
    for name in ("MENU_IDS", "MENU_LABELS", "MENU_PC_LABELS", "TEAM_KEYS", "NO_TEAM", "FIRST_TEAM_HIDDEN"):
        assert getattr(new_items, name) == getattr(old, name), name
    for team in [*TEAMS, old.NO_TEAM, "옛팀"]:
        assert new_items.countable_menu_ids(team, old.MENU_IDS) == old.countable_menu_ids(team, old.MENU_IDS)
        assert new_items.first_default_ids(team) == old.first_default_ids(team)
    assert new.CONFLICT_MESSAGE == old.CONFLICT_MESSAGE
    assert new.SETTINGS_KEY == old.SETTINGS_KEY


@pytest.mark.parametrize("stored", STORED)
def test_every_user_sees_the_same_lines(app: Any, stored: Any) -> None:
    _store(stored)
    with app.app_context():
        _compare_everyone()


def _compare_everyone() -> None:
    assert new.team_defaults_snapshot() == old.team_defaults_snapshot()
    assert new.team_defaults_fingerprint() == old.team_defaults_fingerprint()
    for team in [*TEAMS, old.NO_TEAM]:
        assert new.team_default_ids(team) == old.team_default_ids(team), team
    for user in _users():
        who = (user.role, user.team, user.menu_choice)
        assert new_items.team_key_of(user) == old.team_key_of(user), who
        assert new_items.read_choice(user) == old.read_choice(user), who
        assert new.allowed_menu_ids(user) == old.allowed_menu_ids(user), who
        assert new.visible_menu_ids(user) == old.visible_menu_ids(user), who
    assert new.visible_menu_ids(None) is old.visible_menu_ids(None) is None


def test_current_user_and_answer_kept_within_one_request(app: Any) -> None:
    user = User(id=5, username="u5", role="STAFF", team="CS", is_active=True)
    with app.test_request_context("/erp/dashboard"):
        g.current_user = user
        first = new.visible_menu_ids_for_current_user()
        assert first == old.visible_menu_ids_for_current_user()
        assert new.visible_menu_ids(user) is first
        user.menu_choice = {"add": [], "remove": ["history"]}
        assert new.visible_menu_ids(user) == old.visible_menu_ids(user)
        assert "history" not in new.visible_menu_ids(user)
    with app.test_request_context("/erp/dashboard"):
        assert new.visible_menu_ids_for_current_user() is None


def _queries(code: ModuleType, app: Any, user: User) -> int:
    seen: list[str] = []

    def note(_conn: Any, _cursor: Any, statement: str, *_rest: Any) -> None:
        seen.append(statement)

    event.listen(engine, "before_cursor_execute", note)
    try:
        code.clear_cache()
        with app.test_request_context("/erp/dashboard"):
            for _ in range(3):
                code.visible_menu_ids(user)
                code.team_defaults_fingerprint()
    finally:
        event.remove(engine, "before_cursor_execute", note)
        db_session.remove()
    return len(seen)


@pytest.mark.parametrize("stored", STORED[:2])
def test_no_more_queries_than_before(app: Any, stored: Any) -> None:
    _store(stored)
    db_session.remove()
    user = User(id=5, username="u5", role="STAFF", team="CS", is_active=True)
    assert _queries(new, app, user) == _queries(old, app, user) == 1


@pytest.mark.parametrize("value", [{"as": 1}, "as", None, 5, ["as", "history", "as"], ["없는줄", "as"]])
def test_choice_to_save_is_the_same(value: Any) -> None:
    for hidden in (None, [], ["as"], ["history", "dashboard"]):
        for args in ((value, ["history"]), (["history"], value)):
            assert _answer(new_items.normalize_choice, args, hidden) == _answer(old.normalize_choice, args, hidden)


def _answer(function: Any, args: tuple[Any, ...], hidden: Any) -> Any:
    try:
        return function(*args, team_hidden=hidden)
    except TypeError as err:
        return type(err)


@pytest.mark.parametrize("base", [0, 1, "1", "x", None, True, 1.0, 2])
def test_version_check_is_the_same(base: Any) -> None:
    for current in (0, 1, 2):
        assert new.version_matches(base, current) == old.version_matches(base, current)
