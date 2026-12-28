"""팀 기본 메뉴를 기억하는 일: 언제 비우고, 읽지 못하거나 깨진 값이면 무엇을 남기는가."""
from __future__ import annotations

import logging
from collections.abc import Iterator
from types import ModuleType
from typing import Any

import pytest
from sqlalchemy.exc import OperationalError

import foms.services.common.menu_choice as old
from foms.areas.frame import menu as new
from foms.persistence.main.db import db_session
from models import SystemSetting

KEPT: Any = (9e9, {}, 7)
OTHER = "frame_test_other"


@pytest.fixture(autouse=True)
def _forget() -> Iterator[None]:
    old.clear_cache()
    new.clear_cache()
    yield
    old.clear_cache()
    new.clear_cache()


def _row(value: Any, key: str = new.SETTINGS_KEY) -> SystemSetting:
    row = SystemSetting(setting_key=key, setting_value=value, version=3)
    db_session.add(row)
    return row


@pytest.mark.parametrize("value, warned", [
    ({"v": 1, "teams": {"PRODUCTION": {"hidden": "as"}}}, True),
    ({"v": 1, "teams": {"모르는팀": {"hidden": ["as"]}}}, True),
    ({"v": 1, "teams": {"CS": {"hidden": ["as"]}}}, False),
    (["깨짐"], True),
    (None, False),
])
def test_broken_value_is_warned_and_first_defaults_are_used(
    app: Any, caplog: pytest.LogCaptureFixture, value: Any, warned: bool,
) -> None:
    if value is not None:
        _row(value)
        db_session.commit()
    seen: list[Any] = []
    for code in (old, new):
        caplog.clear()
        with caplog.at_level(logging.WARNING):
            answer = code.team_defaults_snapshot()
        seen.append((answer, [(r.name, r.levelname, r.getMessage()) for r in caplog.records]))
    assert seen[0] == seen[1]
    assert bool(seen[1][1]) == warned
    assert new._parse_defaults(value) == old._parse_defaults(value)


def test_failed_read_is_warned_and_says_version_zero(
    app: Any, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch,
) -> None:
    def cut(*_args: Any, **_more: Any) -> None:
        raise OperationalError("x", {}, Exception("끊김"))

    monkeypatch.setattr(new, "saved_setting", cut)
    with caplog.at_level(logging.WARNING):
        assert new.team_defaults_fingerprint() == "0"
    assert [(r.name, bool(r.exc_info)) for r in caplog.records] == [(old.log.name, True)]
    assert new._Remembered.state is None


def test_only_the_defaults_row_empties_the_memory(app: Any) -> None:
    new._Remembered.state = KEPT
    _row({}, OTHER)
    db_session.commit()
    assert new._Remembered.state == KEPT
    _row({}, OTHER + "2")
    _row({"v": 1, "teams": {}})
    db_session.flush()
    assert new._Remembered.state is None


def test_memory_is_emptied_again_at_the_real_commit(app: Any) -> None:
    """저장점이 끝난 뒤 다른 요청이 옛 값을 다시 읽어 두었어도, 진짜 커밋 때 한 번 더 비운다."""
    with db_session.begin_nested():
        _row({"v": 1, "teams": {}})
    new._Remembered.state = KEPT
    db_session.commit()
    assert new._Remembered.state is None
    new._Remembered.state = KEPT
    db_session.commit()
    assert new._Remembered.state == KEPT


@pytest.mark.parametrize("code", [old, new])
def test_refused_first_save_takes_back_the_rest_of_the_work(
    app: Any, monkeypatch: pytest.MonkeyPatch, code: ModuleType,
) -> None:
    nothing_yet = new.saved_setting(db_session, new.SETTINGS_KEY)
    row = _row({"v": 1, "teams": {}})
    _row({"n": 1}, OTHER)
    db_session.commit()
    if code is old:
        monkeypatch.setattr(old, "_row", lambda db, *, lock=False: None)
    else:
        monkeypatch.setattr(new, "locked_setting", lambda db, key: nothing_yet)
    db_session.query(SystemSetting).filter_by(setting_key=OTHER).one().setting_value = {"n": 2}
    with pytest.raises(old.MenuChoiceError):
        code.save_team_defaults(db_session, {"SALES": ["as"]}, base_version=0)
    db_session.commit()
    assert db_session.query(SystemSetting).filter_by(setting_key=OTHER).one().setting_value == {"n": 1}
    assert row.version == 3
