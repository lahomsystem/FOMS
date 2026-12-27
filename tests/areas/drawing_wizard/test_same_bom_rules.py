"""자재 셈 규칙을 읽고 저장하는 새 코드가 옛 코드와 같은 답 · 값 · 기록을 내는지 견준다."""

from __future__ import annotations

from typing import Any

import pytest

from db import db_session
from foms.services import drawing_wizard_bom_rules as old
from tests.areas.drawing_wizard import world

from foms.areas.drawing_wizard.service import bom_rules as new  # isort: skip

KEY = "drawing_wizard_bom_rules"
STORED = [None, {}, "글", {"rod_cut": 40, "maida_w_cut": "글", "door_std_heights": [1960, 1900]}, {"모르는 칸": 1}]


def _update(code: Any, who: int | None, payload: Any, version: int | None) -> Any:
    return code.update_bom_rules(db_session, actor_user_id=who, payload=payload, if_match_version=version)


@pytest.fixture
def both(app: Any, monkeypatch: pytest.MonkeyPatch) -> Any:
    """같은 값으로 옛 저장과 새 저장을 견준다."""
    return lambda *args: world.same(monkeypatch, lambda: _update(old, *args), lambda: _update(new, *args))


@pytest.fixture
def read(app: Any, monkeypatch: pytest.MonkeyPatch) -> Any:
    """옛 읽기와 새 읽기를 견준다."""
    return lambda: world.same(monkeypatch, lambda: old.load_bom_rules(db_session), lambda: new.load_bom_rules(db_session))[0]


def test_read_defaults(read: Any) -> None:
    answer = read()
    assert (answer["label"], answer["version"], answer["changed_by"]) == ("d1", 0, None)
    assert new.DEFAULT_RULES == old.DEFAULT_RULES and new.RULE_RANGES == old.RULE_RANGES


@pytest.mark.parametrize("value", STORED)
@pytest.mark.parametrize("version", [1, 3])
def test_read_stored(read: Any, value: Any, version: int) -> None:
    world.store(KEY, value, version=version)
    answer = read()
    assert (answer["label"], answer["version"]) == (f"s{version}", version)
    assert answer["rules"]["rod_cut"] == (40 if isinstance(value, dict) and "rod_cut" in value else 35)


def test_read_who_changed(read: Any) -> None:
    who = world.person()
    _update(old, who.id, {"rod_cut": 41}, 0)
    db_session.commit()
    answer = read()
    assert answer["changed_by"] == who.name and answer["changed_at"]


def test_first_save(both: Any) -> None:
    answer, tables = both(world.person().id, {"rod_cut": 41}, 0)
    assert (answer["label"], answer["version"], answer["rules"]["rod_cut"]) == ("s1", 1, 41)
    row, = [r for r in tables["system_settings"] if r["setting_key"] == KEY]
    assert (row["version"], row["setting_value"]) == (1, answer["rules"])
    assert tables["security_logs"][-1]["detail"] == {"key": KEY, "version": 1, "changed": {"rod_cut": [35, 41]}}


@pytest.mark.parametrize("payload", [{}, {"rod_cut": 40}, {"door_std_heights": [2000, 2100]}])
def test_save_over(both: Any, payload: dict) -> None:
    world.store(KEY, STORED[3], version=5)
    answer, tables = both(None, payload, 5)
    assert answer["version"] == 6
    changed = tables["security_logs"][-1]["detail"]["changed"]
    assert ("rod_cut" in changed) is (payload != {"rod_cut": 40})


@pytest.mark.parametrize(("payload", "version", "status"), [
    ({}, None, 428), ({}, 4, 409), ({}, 0, 409), ([], 5, 400), ({"없는 칸": 1}, 5, 400), ({"rod_cut": 999}, None, 400),
])
def test_refused(both: Any, payload: Any, version: int | None, status: int) -> None:
    world.store(KEY, {"rod_cut": 40}, version=5)
    answer, tables = both(world.person().id, payload, version)
    assert answer[2] == status and answer[4] == (5 if status == 409 else None)
    assert "security_logs" not in tables


@pytest.mark.parametrize("version", [None, 1])
def test_refused_without_a_row(both: Any, version: int | None) -> None:
    answer, _ = both(None, {}, version)
    assert answer[2] == (428 if version is None else 409)
