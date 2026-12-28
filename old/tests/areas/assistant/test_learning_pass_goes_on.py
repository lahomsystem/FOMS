"""배우기 바퀴는 한 길이 실패해도 멈추지 않고 다음 길로 이어 간다."""

import datetime
from unittest.mock import MagicMock

import pytest

from foms.areas.assistant.service import learning_pass
from foms.areas.assistant.service.ai.spend import BrainError
from foms.core.settings import SettingConflictError
from foms.services.brain.embeddings import BrainError as SharedBrainError

STEPS = ("run_photo_desc", "run_weekly_fix", "run_photo_learning", "run_handoff_learning", "run_link_day",
         "run_case_link", "resort_cards", "run_latest_models", "run_weekly_eval", "run_eval_grow")
NOW = datetime.datetime(2026, 12, 16, 3, 0, tzinfo=datetime.timezone.utc)


def _run(monkeypatch, broken, error):
    for name in STEPS:
        monkeypatch.setattr(learning_pass, name, lambda *a, **k: {"done": 1})
    monkeypatch.setattr(learning_pass, broken, MagicMock(side_effect=error))
    session = MagicMock()
    return session, learning_pass.run_learning(session, now=NOW, stop_check=lambda: None)


@pytest.mark.parametrize(("broken", "step", "error"), [
    ("run_photo_desc", "photo_desc", BrainError("x")),
    ("run_case_link", "case_link", SharedBrainError("x")),
    ("run_weekly_eval", "weekly_eval", SettingConflictError(1)),
])
def test_one_broken_step_does_not_stop_the_rest(monkeypatch, broken, step, error):
    session, out = _run(monkeypatch, broken, error)
    assert out[step] == {"error": type(error).__name__}
    assert [name for name, result in out.items() if result == {"done": 1}] == [n for n in out if n != step]
    assert len(out) == len(STEPS)
    session.rollback.assert_called_once_with()


def test_a_bug_still_goes_up(monkeypatch):
    with pytest.raises(KeyError):
        _run(monkeypatch, "run_case_link", KeyError("x"))
