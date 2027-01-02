"""AI 시험의 드문 갈래(앞 대화를 못 읽음 · 판정자를 못 부름 · 다시 켠 뒤 정리)가 옛 자리와 새 자리에서 같은지 본다."""

from __future__ import annotations

import datetime
from decimal import Decimal
from types import ModuleType, SimpleNamespace
from typing import Any, Callable

import pytest

from db import db_session
from foms.areas.ai_staff.service import ask_eval as new_ask
from foms.areas.ai_staff.service.evals import context as new_context
from foms.areas.ai_staff.service.evals import handoff as new_handoff
from foms.areas.ai_staff.service.evals import marks as new_marks
from foms.areas.ai_staff.service.evals import meaning as new_meaning
from foms.areas.ai_staff.service.evals import restart as new_restart
from foms.services.ai_staff import ask_eval as old_ask
from foms.services.ai_staff import evals_context as old_context
from foms.services.ai_staff import evals_handoff as old_handoff
from foms.services.ai_staff import evals_marks as old_marks
from foms.services.ai_staff import evals_meaning as old_meaning
from foms.services.ai_staff import evals_restart as old_restart
from foms.services.cs_agent.brain_spend import BrainUnavailable
from models import SystemSetting
from tests.areas.ai_staff.evals_pair import clear, on_the_old_side, share_imports, stored, watched

ev = on_the_old_side("tests.domains.test_ai_staff_evals")

NOW = datetime.datetime(2026, 5, 20, 5, 0)


def boom(error: Exception) -> Callable[..., Any]:
    """부르면 ``error`` 를 던지는 함수."""
    def raise_it(*_args: Any, **_kwargs: Any) -> Any:
        raise error
    return raise_it


def outcome(run: Callable[[], Any]) -> tuple[str, Any]:
    """답이나 던진 것."""
    try:
        return "답", run()
    except Exception as exc:  # noqa: BLE001 — 두 자리가 같은 것을 던지는지 견준다
        return type(exc).__name__, (str(exc), getattr(exc, "code", None), getattr(exc, "fields", None))


@pytest.mark.parametrize(("score", "mode"), [
    ({}, "모르는 방식"),
    ({"answerable": 1, "hit": 2, "unanswerable": 0, "unknown_ok": 0}, "answer"),
])
def test_a_wrong_score_is_refused_and_not_kept(app: Any, score: dict[str, Any], mode: str) -> None:
    results = []
    for module in (old_ask, new_ask):
        clear()
        refused = outcome(lambda module=module: module.record_ask_eval(db_session, score, mode=mode, now=NOW))
        results.append((refused, stored()))
    assert results[0] == results[1]
    assert results[1][0][0] == "ValueError" and results[1][1]["설정"] == []


@pytest.mark.parametrize("kept", [None, ["목록"], {"mode": "모르는 방식"}, {"mode": "answer", "answerable": -1}])
def test_a_broken_score_row_reads_as_nothing(app: Any, kept: Any) -> None:
    clear()
    if kept is not None:
        db_session.add(SystemSetting(setting_key=old_ask.ASK_EVAL_KEY, setting_value=kept))
        db_session.commit()
    assert old_ask.read_ask_eval(db_session) is None
    assert new_ask.read_ask_eval(db_session) is None


def expanded(monkeypatch: pytest.MonkeyPatch, module: ModuleType) -> tuple[Any, ...]:
    """읽기 도구를 만들지 못할 때 한 차례를 넓힌 결과."""
    monkeypatch.setattr(module, "switch_value", lambda _cfg, _name: True)
    monkeypatch.setattr(module, "OpenApiReader", boom(module.ChannelReadError("합성")))
    case = old_context.EvalCase(turn_id=7, kind="past", brand="LAHOM", chat_id="pair-chat-7", question="합성 질문",
                                context="[손님] 합성 앞 말", asked_at=NOW)
    run = SimpleNamespace(cfg=None, reader=None, tally=SimpleNamespace(ctx_cases={"1": "앞 차례"}))
    made = module.expand(run, case)
    return made is case, run.reader, run.tally.ctx_cases


def test_a_reader_that_cannot_be_made_keeps_the_stored_context(monkeypatch: pytest.MonkeyPatch) -> None:
    share_imports(monkeypatch, old_context, new_context)
    old, new = (expanded(monkeypatch, module) for module in (old_context, new_context))
    assert new == old
    assert new == (True, None, {"1": "앞 차례", "7": old_context.STORED})


def kind_of(module: ModuleType, reason: str) -> str:
    """넘김 하나를 가른다."""
    return module.handoff_kind(None, None, cfg=None, now=NOW, cap=Decimal("1"), reason=reason, question="합성 질문",
                               staff_reply="합성 직원 답", context="[손님] 합성 앞 말", knowledge=ev.KNOWLEDGE)


@pytest.mark.parametrize("reason", sorted(old_handoff.RULE_REASONS))
def test_a_rule_reason_needs_no_judge(reason: str) -> None:
    assert kind_of(new_handoff, reason) == kind_of(old_handoff, reason) == old_handoff.KIND_RULE


def test_a_handoff_judge_that_cannot_be_called_is_unknown(monkeypatch: pytest.MonkeyPatch) -> None:
    share_imports(monkeypatch, old_handoff, new_handoff)
    monkeypatch.setattr(old_handoff.brain, "_send", boom(BrainUnavailable("timeout")))
    old, new = (kind_of(module, "모르는 까닭") for module in (old_handoff, new_handoff))
    assert new == old == old_handoff.KIND_UNKNOWN


def test_a_meaning_judge_that_cannot_be_called_is_unknown(monkeypatch: pytest.MonkeyPatch) -> None:
    share_imports(monkeypatch, old_meaning, new_meaning)
    monkeypatch.setattr(old_meaning.brain, "_send", boom(BrainUnavailable("timeout")))
    old, new = (module.meaning_verdict(None, None, cfg=None, now=NOW, cap=Decimal("1"), question="합성 질문",
                                       staff_reply="합성 직원 답", draft="합성 초안") for module in (old_meaning, new_meaning))
    assert new == old == old_meaning.UNKNOWN


@pytest.mark.parametrize("body", [None, [], "글", 3])
def test_a_grade_that_is_not_a_table_is_refused(monkeypatch: pytest.MonkeyPatch, body: Any) -> None:
    share_imports(monkeypatch, old_marks, new_marks)
    old, new = (outcome(lambda module=module: module._parse(body)) for module in (old_marks, new_marks))
    assert new == old
    assert new[1][1:] == ("EVAL_MARK_SHAPE", ("mark",))


def restarted(module: ModuleType) -> tuple[Any, ...]:
    """결과 줄이 하나도 없을 때의 정리와, 다시 넣지 못한 것이 없을 때의 풀기."""
    clear()
    with watched(old_restart, new_restart) as seen:
        swept = module.sweep_for_restart(db_session, NOW)
        gone = module.give_up(db_session, NOW, [])
        db_session.flush()
        happened = list(seen)
    return list(swept), swept.released, gone, happened, stored()


def test_a_restart_with_no_result_row_writes_nothing(app: Any) -> None:
    old, new = restarted(old_restart), restarted(new_restart)
    assert new == old
    assert new[:3] == ([], 0, 0) and new[4]["설정"] == []
