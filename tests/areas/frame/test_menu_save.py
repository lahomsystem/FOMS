"""팀 기본 메뉴 저장: 옛 코드와 새 코드가 같은 줄을 남기고, 같은 때에 같은 말로 거절하는가."""
from __future__ import annotations

from collections.abc import Iterator
from types import ModuleType
from typing import Any

import pytest

import foms.services.common.menu_choice as old
from foms.areas.frame import menu as new
from foms.core.settings import saved_setting
from foms.persistence.main.db import db_session
from models import SystemSetting

STEPS: list[tuple[Any, Any]] = [
    ({"CS": ["history", "as", "history"]}, 0),
    ({"SALES": []}, 1),
    ({"CS": []}, 1),
    ({"CS": []}, "x"),
    ({"모르는팀": []}, 2),
    ({"CS": ["없는줄"]}, 2),
    ({"CS": "as"}, 2),
    (["CS"], 2),
    ({"PRODUCTION": ["dashboard"]}, "2"),
]


@pytest.fixture(autouse=True)
def _forget() -> Iterator[None]:
    old.clear_cache()
    new.clear_cache()
    yield
    old.clear_cache()
    new.clear_cache()


def _row() -> Any:
    db_session.remove()
    row = db_session.query(SystemSetting).filter_by(setting_key=old.SETTINGS_KEY).first()
    return None if row is None else (row.setting_value, row.version, row.description)


def _play(code: ModuleType) -> list[Any]:
    said: list[Any] = []
    for hidden, base in STEPS:
        try:
            said.append(code.save_team_defaults(db_session, hidden, base_version=base))
            db_session.commit()
        except old.MenuChoiceError as refused:
            db_session.rollback()
            said.append((str(refused), refused.status))
        said.append((_row(), code.team_defaults_snapshot()))
    return said


def test_saving_is_the_same(app: Any) -> None:
    before = _play(old)
    db_session.query(SystemSetting).filter_by(setting_key=old.SETTINGS_KEY).delete()
    db_session.commit()
    old.clear_cache()
    new.clear_cache()
    assert _play(new) == before
    assert before[-1][0][1] == 3


def test_a_save_by_either_code_is_seen_at_once_by_both(app: Any) -> None:
    for turn, (writer, team) in enumerate(((old, "CS"), (new, "SALES"), (old, "SALES"))):
        assert new.team_defaults_fingerprint() == old.team_defaults_fingerprint() == str(turn)
        writer.save_team_defaults(db_session, {team: ["as"]}, base_version=turn)
        db_session.commit()
        assert new.team_default_ids(team) == old.team_default_ids(team)
        assert "as" not in new.team_default_ids(team)


def test_rolled_back_save_is_forgotten(app: Any) -> None:
    """줄이 이미 있을 때로 본다. SQLite 는 저장점에 넣은 새 줄을 바깥에서 되돌리지 못한다(PostgreSQL 은 되돌린다)."""
    new.save_team_defaults(db_session, {}, base_version=0)
    db_session.commit()
    new.save_team_defaults(db_session, {"CS": ["as"]}, base_version=1)
    assert new.team_defaults_fingerprint() == "2"
    db_session.rollback()
    assert new.team_defaults_fingerprint() == "1"


def test_a_row_written_directly_is_seen_at_once(app: Any) -> None:
    assert new.team_defaults_fingerprint() == "0"
    db_session.add(SystemSetting(setting_key=new.SETTINGS_KEY, setting_value={"v": 1, "teams": {}}, version=9))
    db_session.commit()
    assert new.team_defaults_fingerprint() == "9"


def test_first_save_that_came_second_is_refused(app: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    """줄이 없을 때 둘이 함께 처음 저장하면, 늦은 쪽은 409 를 받고 세션은 다시 쓸 수 있다."""
    nothing_yet = saved_setting(db_session, new.SETTINGS_KEY)
    new.save_team_defaults(db_session, {"CS": ["as"]}, base_version=0)
    db_session.commit()
    monkeypatch.setattr(new, "locked_setting", lambda db, key: nothing_yet)
    kept = (9e9, {"CS": frozenset({"history"})}, 7)
    new._Remembered.state = kept
    with pytest.raises(old.MenuChoiceError) as refused:
        new.save_team_defaults(db_session, {"SALES": ["as"]}, base_version=0)
    assert (str(refused.value), refused.value.status) == (old.CONFLICT_MESSAGE, 409)
    assert new._Remembered.state is None
    version, hidden = new.team_defaults_snapshot()
    assert version == 1 and hidden["CS"] == ("as",) and hidden["SALES"] == ()


def test_the_writer_forgets_before_the_commit(app: Any) -> None:
    new.save_team_defaults(db_session, {}, base_version=0)
    db_session.commit()
    new.team_defaults_fingerprint()
    new.save_team_defaults(db_session, {"CS": ["as"]}, base_version=1)
    assert new._Remembered.state is None
    db_session.rollback()
