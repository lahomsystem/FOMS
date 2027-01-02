"""AI 시험을 이어 풀다 줄이 풀린 때와 소스를 못 읽는 때가 옛 자리와 새 자리에서 같은지 본다."""

from __future__ import annotations

import logging
import pathlib
from types import ModuleType, SimpleNamespace
from typing import Any, Callable

import pytest

from foms.areas.ai_staff.service.evals import resume as new_resume
from foms.services.ai_staff import evals_resume as old_resume
from tests.areas.ai_staff.evals_pair import share_imports


def answers(log: list[Any], name: str, answer: Any = None) -> Callable[..., Any]:
    """부른 것을 적고 ``answer`` 를 돌려주는 함수."""
    def fake(*_args: Any, **kwargs: Any) -> Any:
        log.append((name, sorted((key, repr(value)) for key, value in kwargs.items() if key != "plan")))
        return answer
    return fake


def resumed(monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, module: ModuleType, step: str,
            alive: bool) -> tuple[Any, ...]:
    """결과 줄 고치기가 ``alive`` 를 답할 때 한 단계의 답 · 부른 차례 · 기록."""
    log: list[Any] = []
    empty = SimpleNamespace(past=[], risk=[], added=[])
    local = {"changed": False, "restore": None, "remaining": ([], []), "key_of": "열쇠", "_setup": {}, "_model_of": "모델",
             "plan_of": {}}
    borrowed = [(module.store, {"update_run": alive, "cases_of": empty, "build_eval_set": empty}),
                (module.repeat, {"without_excluded": empty}),
                (module.added, {"attach": empty, "start": {}, "cases_of": [], "remaining": []})]
    session = SimpleNamespace(commit=lambda: log.append("커밋"), rollback=lambda: log.append("되돌림"), execute=answers(log, "지우기"))
    run = SimpleNamespace(session=session, run_id=3, now=lambda: "지금", attempt=1, row={"plan": {}}, settings=None,
                          tally=SimpleNamespace(past={}, risk={}, added={}, setup={}, fields=lambda: {}))
    caplog.clear()
    with monkeypatch.context() as patch:
        for name, answer in local.items():
            patch.setattr(module, name, answers(log, name, answer))
        for owner, fakes in borrowed:
            for name, answer in fakes.items():
                patch.setattr(owner, name, answers(log, name, answer))
        args = (run, "stale", "resume_changed") if step == "_stop" else (run,)
        with caplog.at_level(logging.INFO):
            answer = getattr(module, step)(*args)
    return answer, log, [(record.levelname, record.getMessage()) for record in caplog.records]


@pytest.mark.parametrize("step", ["_stop", "_first", "_again"])
@pytest.mark.parametrize("alive", [False, True])
def test_a_run_line_that_was_released_is_left_alone(monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
                                                     step: str, alive: bool) -> None:
    share_imports(monkeypatch, old_resume, new_resume)
    old, new = (resumed(monkeypatch, caplog, module, step, alive) for module in (old_resume, new_resume))
    assert new == old
    assert ("되돌림" in new[1]) is (not alive)


def hashed(monkeypatch: pytest.MonkeyPatch, module: ModuleType, read: Callable[..., bytes]) -> str:
    """소스 읽기를 ``read`` 로 바꾼 해시. 외워 둔 값은 앞뒤로 버린다."""
    module.source_hash.cache_clear()
    try:
        with monkeypatch.context() as patch:
            patch.setattr(pathlib.Path, "read_bytes", read)
            return module.source_hash()
    finally:
        module.source_hash.cache_clear()


def broken(_path: pathlib.Path) -> bytes:
    raise OSError("합성")


@pytest.mark.parametrize("module", [old_resume, new_resume])
def test_a_source_that_cannot_be_read_counts_as_empty(monkeypatch: pytest.MonkeyPatch, module: ModuleType) -> None:
    assert hashed(monkeypatch, module, broken) == hashed(monkeypatch, module, lambda _path: b"")
