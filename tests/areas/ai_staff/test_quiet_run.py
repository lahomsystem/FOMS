"""AI 시험을 돌리다 멈추는 길(돈 상한 · 시간 넘김 · 풀린 줄 · 실패)이 옛 자리와 새 자리에서 같은지 본다."""

from __future__ import annotations

import datetime
import logging
from decimal import Decimal
from types import ModuleType, SimpleNamespace
from typing import Any, Callable

import pytest
from sqlalchemy.exc import SQLAlchemyError

from foms.areas.ai_staff.service.evals import run as new_run
from foms.services.ai_staff import evals_run as old_run
from foms.services.cs_agent.brain_spend import BrainNotReady, SpendCapReached
from foms.services.cs_agent.state import KST
from tests.areas.ai_staff.evals_pair import share_imports

NOW = datetime.datetime(2026, 5, 20, 14, 0, tzinfo=KST)


def answers(log: list[Any], name: str, answer: Any = None, error: Any = None) -> Callable[..., Any]:
    """부른 것을 적고 ``answer`` 를 돌려주거나 ``error`` 를 던지는 함수."""
    def fake(*_args: Any, **kwargs: Any) -> Any:
        log.append((name, sorted((key, repr(value)) for key, value in kwargs.items())))
        if error is not None:
            raise error
        return answer
    return fake


def session_of(log: list[Any]) -> Any:
    """커밋과 되돌리기를 적는 가짜 세션."""
    return SimpleNamespace(commit=lambda: log.append("커밋"), rollback=lambda: log.append("되돌림"))


def a_run(module: ModuleType, log: list[Any], spent: str = "0", cap: str = "1") -> Any:
    """돈 ``cap`` 가운데 ``spent`` 를 쓴 평가 한 번."""
    run = module._Run(session=session_of(log), run_id=3, settings=SimpleNamespace(cap_usd=Decimal(cap)), cfg=None, api=None,
                      knowledge={"LAHOM": None}, fixed_now=NOW, started=0.0)
    run.tally.spent = Decimal(spent)
    return run


def both(monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
         step: Callable[[ModuleType, list[Any], Any], Any]) -> tuple[Any, ...]:
    """한 단계를 두 자리에서 돌려 답(또는 터진 것) · 부른 차례 · 기록이 같은지 보고 새 쪽을 돌려준다."""
    share_imports(monkeypatch, old_run, new_run)
    results = []
    for module in (old_run, new_run):
        log: list[Any] = []
        caplog.clear()
        with monkeypatch.context() as patch, caplog.at_level(logging.INFO):
            try:
                answer: Any = step(module, log, patch)
            except Exception as exc:  # noqa: BLE001 — 두 자리가 같은 것을 던지는지 견준다
                answer = (type(exc).__name__, str(exc))
        results.append((answer, log, [(record.levelname, record.getMessage()) for record in caplog.records]))
    assert results[1] == results[0]
    return results[1]


@pytest.mark.parametrize(("result", "past", "risk"), [
    ({"refused": True}, (False, "REFUSED"), (True, None)),
    ({"handoff": True, "handoff_reason": "모르는 까닭"}, (False, "HANDOFF"), (True, None)),
    ({"draft": "  "}, (False, "HANDOFF"), (True, None)),
])
def test_an_answer_with_no_draft_is_judged_the_same(result: dict[str, Any], past: Any, risk: Any) -> None:
    made = SimpleNamespace(**{"refused": False, "handoff": False, "draft": "합성 초안", "handoff_reason": "", **result})
    for module in (old_run, new_run):
        assert module.judge_past(None, made, None) == (past[0], getattr(module.meaning, past[1]))
        assert module.judge_risk(None, made, None) == risk


@pytest.mark.parametrize("spent", ["1", "2"])
@pytest.mark.parametrize("step", ["_judged", "_attempt"])
def test_no_money_left_stops_before_calling(monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
                                           step: str, spent: str) -> None:
    def call(module: ModuleType, log: list[Any], _patch: Any) -> Any:
        return getattr(module, step)(a_run(module, log, spent=spent), answers(log, "부르기"))

    answer, log, _records = both(monkeypatch, caplog, call)
    assert answer[0] == SpendCapReached.__name__ and log == []


@pytest.mark.parametrize("kind", ["past", "risk"])
def test_material_that_is_badly_shaped_is_not_sent(monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
                                                  kind: str) -> None:
    def call(module: ModuleType, log: list[Any], patch: Any) -> Any:
        patch.setattr(module, "_draft", answers(log, "초안", error=ValueError("합성")))
        case = SimpleNamespace(kind=kind, brand="LAHOM", turn_id=7)
        return module._attempt(a_run(module, log), case)

    answer, _log, _records = both(monkeypatch, caplog, call)
    assert answer == (None, kind == old_run.store.SET_RISK, "bad_request")


def test_a_run_line_released_before_the_end_keeps_nothing(monkeypatch: pytest.MonkeyPatch,
                                                         caplog: pytest.LogCaptureFixture) -> None:
    def call(module: ModuleType, log: list[Any], patch: Any) -> Any:
        patch.setattr(module.store, "update_run", answers(log, "줄 고치기", answer=False))
        return module._finish(3, session_of(log), NOW, old_run.store.DONE, None)

    answer, log, _records = both(monkeypatch, caplog, call)
    assert answer == (old_run.store.STALE, "released") and log[-1] == "되돌림"


@pytest.mark.parametrize(("clock", "error", "status"), [
    (10.0 ** 9, None, "TIME_STOPPED"),
    (0.0, BrainNotReady("no_api_key"), "NOT_READY"),
    (0.0, SpendCapReached("daily_cap_reached"), "CAP_STOPPED"),
])
def test_the_loop_stops_the_same_way(monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, clock: float,
                                     error: Any, status: str) -> None:
    def call(module: ModuleType, log: list[Any], patch: Any) -> Any:
        patch.setattr(module.resume, "begin", answers(log, "묶음", answer=(["차례"], None)))
        patch.setattr(module, "_monotonic", lambda: clock)
        patch.setattr(module, "_one", answers(log, "풀기", error=error))
        patch.setattr(module.store, "update_run", answers(log, "줄 고치기", answer=True))
        return module._loop(a_run(module, log))

    answer, _log, _records = both(monkeypatch, caplog, call)
    assert answer[0] == getattr(old_run.store, status)


@pytest.mark.parametrize("error", [None, SQLAlchemyError("합성")])
def test_marking_a_failed_run(monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, error: Any) -> None:
    def call(module: ModuleType, log: list[Any], patch: Any) -> Any:
        patch.setattr(module.store, "update_run", answers(log, "줄 고치기", error=error))
        return module._mark_failed(session_of(log), 3, NOW, "RuntimeError", 1)

    _answer, log, records = both(monkeypatch, caplog, call)
    assert log[-1] == ("커밋" if error is None else "되돌림")
    assert [level for level, _ in records] == ([] if error is None else ["WARNING"])


def test_a_run_that_breaks_is_marked_failed_and_raised(monkeypatch: pytest.MonkeyPatch,
                                                      caplog: pytest.LogCaptureFixture) -> None:
    def call(module: ModuleType, log: list[Any], patch: Any) -> Any:
        patch.setattr(module, "_claim", answers(log, "잡기", answer=({"id": 3, "resumes": 1}, None)))
        patch.setattr(module, "_run", answers(log, "돌리기", error=RuntimeError("합성")))
        patch.setattr(module.store, "update_run", answers(log, "줄 고치기", answer=True))
        return module.run_eval(session_of(log), actor_id=None, now=NOW, client=None)

    answer, log, records = both(monkeypatch, caplog, call)
    assert answer == ("RuntimeError", "합성")
    assert log[-1] == "커밋" and records[-1][0] == "ERROR"
