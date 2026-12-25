"""양식 묶음을 읽고 저장하는 새 코드가 옛 코드와 같은 답 · 값 · 기록을 내는지 견준다."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import pytest

from db import db_session
from foms.services import drawing_wizard_presets as old
from tests.areas.drawing_wizard import world

from foms.areas.drawing_wizard.queries import presets as new_queries  # isort: skip
from foms.areas.drawing_wizard.service import presets as new  # isort: skip

KEY = "drawing_wizard_presets"
GOOD = [{"label": " 서랍 ", "text": " [SR] 60*2440 "}, {"text": "이름 없는 줄\n둘째 줄"}]
STORED = [None, [], {"엉뚱한": 1}, "글", [{"label": "가", "text": "나"}, {"text": ""}, 3, {"label": 5, "text": "다"}]]


def _update(code: Any, who: int | None, payload: Any, version: int | None, key: str | None = None, now: Any = world.NOW) -> Any:
    return code.update_wizard_presets(db_session, actor_user_id=who, payload=payload, if_match_version=version,
                                      idempotency_key=key, now=now)


@pytest.fixture
def both(app: Any, monkeypatch: pytest.MonkeyPatch) -> Any:
    """같은 값으로 옛 저장과 새 저장을 견준다."""
    return lambda *args, **kwargs: world.same(monkeypatch, lambda: _update(old, *args, **kwargs),
                                              lambda: _update(new, *args, **kwargs))


@pytest.mark.parametrize("value", STORED)
def test_read(app: Any, monkeypatch: pytest.MonkeyPatch, value: Any) -> None:
    world.same(monkeypatch, old.load_wizard_presets, new.load_wizard_presets)
    world.store(KEY, value, version=4)
    answer, _ = world.same(monkeypatch, old.load_wizard_presets, new.load_wizard_presets)
    assert answer == ([{"label": "가", "text": "나"}] if value == STORED[-1] else [])


def test_version(app: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    def versions() -> Any:
        return world.same(monkeypatch, lambda: old.current_presets_version(db_session),
                          lambda: new_queries.current_presets_version(db_session))[0]

    assert versions() == 0
    world.store(KEY, [], version=7)
    assert versions() == 7


def test_first_save(both: Any) -> None:
    who = world.person().id
    answer, tables = both(who, GOOD, 0, "요청-1")
    assert answer["version"] == 1 and answer["replayed"] is False
    assert [row["label"] for row in answer["presets"]] == ["서랍", "이름 없는 줄"]
    row, = [r for r in tables["system_settings"] if r["setting_key"] == KEY]
    assert (row["version"], row["setting_value"]) == (1, answer["presets"])
    assert tables["security_logs"][-1]["message"] == f"DRAWING_WIZARD_PRESET_UPDATE key={KEY} version=1"
    assert tables["system_setting_receipts"][0]["idempotency_key"] == "요청-1"


def test_save_over(both: Any) -> None:
    who = world.person().id
    world.store(KEY, [{"label": "옛", "text": "옛 글"}], version=5)
    answer, tables = both(who, GOOD, 5)
    assert answer["version"] == 6
    row, = [r for r in tables["system_settings"] if r["setting_key"] == KEY]
    assert (row["version"], row["description"]) == (6, "지어낸 설명")


@pytest.mark.parametrize(("payload", "version", "status"), [
    (GOOD, None, 428), (GOOD, 4, 409), (GOOD, 0, 409), (GOOD, 6, 409), ("글", 5, 400), ([1], 5, 400),
    ([{"text": "가", "color": 1}], 5, 400), ("글", None, 400),
])
def test_refused(both: Any, payload: Any, version: int | None, status: int) -> None:
    who = world.person().id
    world.store(KEY, [], version=5)
    answer, tables = both(who, payload, version)
    assert answer[2] == status and answer[4] == (5 if status == 409 else None)
    assert "system_setting_receipts" not in tables


@pytest.mark.parametrize("version", [None, 1])
def test_refused_without_a_row(both: Any, version: int | None) -> None:
    answer, _ = both(world.person().id, GOOD, version)
    assert answer[2:5] == ([428, "PRECONDITION_REQUIRED", None] if version is None else [409, "REVISION_CONFLICT", 0])


@pytest.mark.parametrize(("payload", "later", "want"), [
    (GOOD, timedelta(hours=1), None), (GOOD[:1], timedelta(hours=1), "IDEMPOTENCY_KEY_CONFLICT"),
    (GOOD, timedelta(hours=25), "IDEMPOTENCY_KEY_EXPIRED"),
])
@pytest.mark.parametrize("version", [0, None])
def test_sent_again(both: Any, payload: Any, later: timedelta, want: str | None, version: int | None) -> None:
    who = world.person().id
    _update(old, who, GOOD, 0, "요청-1")
    db_session.commit()
    answer, tables = both(who, payload, version, "요청-1", now=world.NOW + later)
    assert (answer["replayed"] is True and answer["version"] == 1) if want is None else answer[3] == want
    assert len(tables["system_setting_receipts"]) == 1


def test_same_key_from_another_person(both: Any) -> None:
    _update(old, world.person().id, GOOD, 0, "요청-1")
    db_session.commit()
    answer, tables = both(world.person().id, GOOD, 1, "요청-1")
    assert answer["version"] == 2 and len(tables["system_setting_receipts"]) == 2


@pytest.mark.parametrize("key", ["요청-1", None])
def test_same_request_finished_first(both: Any, monkeypatch: pytest.MonkeyPatch, key: str | None) -> None:
    """먼저 찾을 때는 없다가 기록을 남길 때 겹치면, 되돌리고 먼저 끝난 쪽의 답을 준다."""
    who = world.person().id
    _update(old, who, GOOD, 0, "요청-1")
    db_session.commit()
    for code in (old, new):
        monkeypatch.setattr(code, "_preset_replay", lambda *_args: None)
    answer, tables = both(who, GOOD, 1, key)
    assert answer["replayed"] is (key is not None)
    assert answer["version"] == (1 if key else 2)
    assert len(tables["system_setting_receipts"]) == (1 if key else 2)
