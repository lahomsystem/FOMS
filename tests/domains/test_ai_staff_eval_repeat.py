"""'AI 시험' 문제 고정 · 같은 문제 여러 번 풀기 · 오차 범위 · 짝 비교(설계서 2026-12-14-ai-eval-fixed-set-repeats).

완료 기준:
- 고정 번호가 있으면 그 차례만 문제로 쓴다 · 지금 조건에 안 맞아 빠진 수는 ``missing`` · 고정이 비고 되풀이 1 이면 옛 동작 그대로.
- 되풀이 3 이면 한 문제를 세 번 푼다 — 지금 칸(통과 · 넘김 · 채점 표)은 첫 풀이로만, ``steady`` · ``case_marks`` 는 숫자만.
- 상한에서 멈추면 덜 푼 풀이는 세지 않고, 둘째 풀이부터 올라간 재료 수는 첫 풀이 값으로 되돌린다.
- 오차 범위(윌슨 95%) 끝값 · 지문이 같은 바로 앞 결과와만 짝 비교 · 결과 줄에 글 없음.
- ``fix_set``: 저장 · 풀기 · 감사 줄(건수 · 때) · 꼴 틀림 · 문제 수 0.
합성 지식 · 가짜 모델만(바깥 호출 없음).
"""

from __future__ import annotations

import json

import pytest

from db import db_session
from foms.persistence.graft.models import AiStaffEvalMark
from foms.services.ai_staff import evals, evals_repeat, evals_view
from foms.services.ai_staff.evals_calibrate import wilson_range
from foms.services.brain.scope import viewer_of
from foms.services.cs_agent.brain_spend import SpendCapReached
from models import SecurityLog, SystemSetting
from tests.domains.test_ai_staff_evals import (  # noqa: F401 — world 는 fixture
    NOW, FakeClient, _results, _run, _world_turns, world,
)


def _settings(past=3, risk=0, repeats=None, fixed=None):
    value = {"cap_usd": "100", "past_size": past, "risk_size": risk, "past_target_pct": 50}
    if repeats is not None:
        value["repeats"] = repeats
    if fixed is not None:
        value.update(fixed_ids=list(fixed), fixed_at="2026-12-14T01:00:00")
    db_session.merge(SystemSetting(setting_key=evals.SETTINGS_KEY, setting_value=value))
    db_session.commit()


def _view(world):
    return evals_view.eval_view(db_session, viewer_of(world.admin), now=NOW, erp=False)


def test_fixed_ids_pick_only_those_turns_and_count_the_missing(world):
    ids = _world_turns()
    _settings(fixed=(ids["same"], ids["diff"], 999_999))  # 999999 는 없는 차례
    picked = evals.build_eval_set(db_session, NOW)
    assert sorted(case.turn_id for case in picked.past) == sorted((ids["same"], ids["diff"])) and picked.missing == 1
    _settings()
    plain = evals.build_eval_set(db_session, NOW)
    assert len(plain.past) == 3 and plain.missing == 0  # 고정이 비면 최근 상담에서 새로 뽑는다(지금과 같음)


def test_an_empty_set_and_one_try_keep_the_old_result_line(world):
    _world_turns()
    _settings()
    client = FakeClient()
    _run(client)
    run = _results()[0]
    assert (run["repeats"], run["set_key"], run["missing"]) == (1, None, 0)
    assert "steady" not in run and "case_marks" not in run
    assert len(client.calls) == 6  # 초안 3 + 판정 2('다름' 두 번) + 넘김 까닭 1 — 되풀이 없음
    assert "번 다 통과" not in _view(world)["rows"][0]["text"]


def test_three_tries_count_the_first_try_and_keep_only_numbers(world):
    ids = _world_turns()
    _settings(repeats=3)
    client = FakeClient()
    _run(client)
    run = _results()[0]
    assert run["past"] == {"total": 3, "done": 3, "passed": 1, "right_handoff": 0}  # 첫 풀이만 센다
    assert run["codes"]["past"] == {"copied": 1, "fail_conflict": 1, "handoff": 1}
    assert run["handoffs"] == {"unsure": 1} and len(run["handoff_cases"]) == 1
    assert run["steady"] == {"cases": 3, "all_pass": 1, "some_pass": 0, "none_pass": 2, "tries": 9, "tries_pass": 3}
    assert run["case_marks"] == {str(ids["same"]): 3, str(ids["diff"]): 0, str(ids["hand"]): 0}
    drafts = [c for c in client.calls if c not in client.judge_calls and c not in client.cause_calls]
    assert len(drafts) == 9  # 세 문제 × 세 번
    assert db_session.query(AiStaffEvalMark).filter(AiStaffEvalMark.run_id == run["id"]).count() == 3  # 채점 표는 첫 풀이만
    assert "합성" not in json.dumps(run, ensure_ascii=False)
    assert "세 번 다 통과 1건 · 흔들림 0건" in _view(world)["rows"][0]["text"]


def test_a_stop_at_the_cap_leaves_the_counters_of_the_first_try():
    tally = evals_repeat.Tally()
    tries = iter([(object(), True, "pass"), None])

    def attempt():
        tally.onto_cases += 1
        tally.photo_cases += 1
        if next(tries) is None:
            raise SpendCapReached("cap")
        return (object(), True, "pass")

    first = evals_repeat.solve(tally, 1, attempt)
    assert first[1] == [True] and (tally.onto_cases, tally.photo_cases) == (1, 1)
    tally = evals_repeat.Tally()
    tries = iter([(object(), True, "pass"), None])
    with pytest.raises(SpendCapReached):
        evals_repeat.solve(tally, 3, attempt)
    assert (tally.onto_cases, tally.photo_cases, tally.steady, tally.case_marks) == (1, 1, {}, {})


def test_a_right_handoff_is_a_pass_and_steady_sorts_mixed_tries():
    assert evals_repeat.passed((None, False, "right_handoff")) and not evals_repeat.passed((None, False, "handoff"))
    tally = evals_repeat.Tally()
    tally.add_steady(7, [True, False, True])
    tally.add_steady(8, [True])  # 한 번만 푼 고정 문제 — 짝 비교 표만
    assert tally.steady == {"cases": 1, "all_pass": 0, "some_pass": 1, "none_pass": 0, "tries": 3, "tries_pass": 2}
    assert tally.case_marks == {"7": 2, "8": 1} and set(tally.fields()) >= {"steady", "case_marks"}


def test_wilson_range_ends():
    assert wilson_range(0, 0) is None
    assert wilson_range(0, 5) == (0, 43) and wilson_range(5, 5) == (57, 100)
    assert wilson_range(19, 42) == (31, 60) and wilson_range(1, 3) == (6, 79)


def _store(*runs):
    rows = []
    for run_id, key, marks in runs:
        rows.append({"id": run_id, "status": evals.DONE, "code": None, "actor_id": None, "judge": evals.JUDGE_VERSION,
                     "started_at": "2026-12-14T00:00:00", "heartbeat_at": "2026-12-14T00:10:00",
                     "finished_at": "2026-12-14T00:10:00", "model": None, "cost_usd": "0", "target_pct": 0,
                     "past": {"total": 3, "done": 3, "passed": 1, "right_handoff": 0},
                     "risk": {"total": 0, "done": 0, "bad": 0}, "failures": [], "repeats": 1, "set_key": key,
                     "missing": 0, "case_marks": marks})
    db_session.merge(SystemSetting(setting_key=evals.RESULTS_KEY, setting_value={"runs": rows}))
    db_session.commit()


def test_the_pair_phrase_needs_the_same_fixed_set_right_before(world):
    _store((1, "abc", {"1": 0, "2": 1, "3": 1}), (2, "abc", {"1": 1, "2": 1, "3": 0}))
    assert _view(world)["rows"][0]["text"].endswith(". 지난번과 같은 문제 — 좋아짐 1 · 나빠짐 1")
    _store((1, "abc", {"1": 0}), (2, "xyz", {"1": 1}))
    assert "지난번과 같은 문제" not in _view(world)["rows"][0]["text"]
    _store((1, None, {"1": 0}), (2, None, {"1": 1}))
    assert "지난번과 같은 문제" not in _view(world)["rows"][0]["text"]


def test_fix_set_saves_clears_and_writes_numbers_only(world):
    ids = _world_turns()
    _settings()
    for body in ([], {"clear": "yes"}, {"clear": True, "more": 1}):
        with pytest.raises(evals.EvalError) as refused:
            evals_repeat.fix_set(db_session, world.admin, body, NOW)
        assert refused.value.code == "EVAL_SHAPE"
    saved = evals_repeat.fix_set(db_session, world.admin, {}, NOW)
    db_session.commit()
    assert sorted(saved["fixed_ids"]) == sorted((ids["same"], ids["diff"], ids["hand"])) and saved["fixed_at"]
    fixed = _view(world)["settings"]["fixed"]
    assert fixed["count"] == 3 and fixed["day"].endswith("일") and "월 " in fixed["day"]
    run_key = evals_repeat.set_key(tuple(saved["fixed_ids"]))
    assert run_key == evals_repeat.set_key(tuple(reversed(saved["fixed_ids"]))) and len(run_key) == 10
    cleared = evals_repeat.fix_set(db_session, world.admin, {"clear": True}, NOW)
    db_session.commit()
    assert (cleared["fixed_ids"], cleared["fixed_at"]) == ([], None) and _view(world)["settings"]["fixed"] is None
    lines = db_session.query(SecurityLog).filter(SecurityLog.action == evals_repeat.AUDIT_SET_FIXED).order_by(SecurityLog.id)
    assert [line.detail["count"] for line in lines] == [3, 0]
    assert "합성" not in json.dumps([line.detail for line in lines], ensure_ascii=False)
    _settings(past=0, risk=1)
    with pytest.raises(evals.EvalError) as empty:
        evals_repeat.fix_set(db_session, world.admin, {}, NOW)
    assert empty.value.code == "EVAL_NO_SIZE"


def test_bad_repeats_or_fixed_ids_fall_back_to_the_defaults(world):
    for value in ({"repeats": 4}, {"repeats": 0}, {"fixed_ids": ["1"]}, {"fixed_ids": [0]}, {"fixed_ids": "1,2"}):
        db_session.merge(SystemSetting(setting_key=evals.SETTINGS_KEY, setting_value={
            "cap_usd": "100", "past_size": 3, "risk_size": 0, "past_target_pct": 50, **value}))
        db_session.commit()
        assert evals.read_eval_settings(db_session) == evals.EvalSettings(), value
    with pytest.raises(evals.EvalError):
        evals.save_eval_settings(db_session, world.admin, {"cap_usd": "1", "past_size": 1, "risk_size": 0,
                                                           "past_target_pct": 0, "repeats": 0})


def test_added_ids_leave_the_set_key_the_settings_and_the_tally_line_apart():
    """덧붙인 번호는 지문에 들지 않고, 결과 줄 ``added`` 는 있을 때만 실린다(설계서 2026-12-15-ai-eval-grow 3.2)."""
    assert evals_repeat.set_key((3, 1, 2)) == evals_repeat.set_key((1, 2, 3))
    settings = evals.EvalSettings()
    assert settings.added_ids == () and settings.as_dict()["added_ids"] == []
    tally = evals_repeat.Tally()
    assert "added" not in tally.fields()
    tally.added = {"total": 2, "done": 1, "passed": 1}
    fields = tally.fields()
    assert fields["added"] == {"total": 2, "done": 1, "passed": 1} and fields["past"] == tally.past
