"""'AI 시험' 뺄 문제(설계서 2026-12-14-ai-eval-noise-fixes 2.3).

완료 기준: 고정 묶음에서 번호를 빼면 그 문제만 빠지고 지문(set_key)은 그대로 · 결과 줄에 ``excluded`` · 설정을 다시 저장해도 목록이 남음 ·
include 로 되살림 · 고정에 없는 번호는 거절 · 감사 줄은 번호 · 수만. 합성 지식 · 가짜 모델만.
"""

from __future__ import annotations

import json

import pytest

from db import db_session
from tests.support.ai_staff_paths import evals, evals_repeat
from models import SecurityLog, SystemSetting
from tests.domains.test_ai_staff_eval_repeat import _settings
from tests.domains.test_ai_staff_evals import (  # noqa: F401 — world 는 fixture
    NOW, FakeClient, _results, _run, _world_turns, world,
)


def _change(world, body):
    saved = evals_repeat.fix_set(db_session, world.admin, body, NOW)
    db_session.commit()
    return saved


def test_excluded_turn_is_dropped_but_the_set_key_stays(world):
    ids = _world_turns()
    fixed = (ids["same"], ids["diff"], ids["hand"])
    _settings(fixed=fixed)
    _run(FakeClient())
    before = _results()[0]
    assert len(before["codes"]["past"]) and before["past"]["total"] == 3 and before["excluded"] == []

    saved = _change(world, {"exclude": [ids["hand"]]})
    assert saved["excluded_ids"] == [ids["hand"]] and sorted(saved["fixed_ids"]) == sorted(fixed)
    client = FakeClient()
    _run(client)
    after = _results()[0]
    assert after["past"]["total"] == 2 and after["excluded"] == [ids["hand"]]
    assert after["set_key"] == before["set_key"] == evals_repeat.set_key(fixed) and after["missing"] == 0


def test_saving_settings_again_keeps_the_excluded_list_and_include_brings_it_back(world):
    ids = _world_turns()
    _settings(fixed=(ids["same"], ids["diff"], ids["hand"]))
    _change(world, {"exclude": [ids["hand"], ids["diff"]]})
    evals.save_eval_settings(db_session, world.admin, {"past_size": 3, "repeats": 2})
    db_session.commit()
    assert evals.read_eval_settings(db_session).excluded_ids == tuple(sorted((ids["hand"], ids["diff"])))
    back = _change(world, {"include": [ids["diff"]]})
    assert back["excluded_ids"] == [ids["hand"]]
    assert _change(world, {"include": [ids["hand"]]})["excluded_ids"] == []


def test_numbers_outside_the_fixed_set_or_bad_shapes_are_refused_and_audit_has_numbers_only(world):
    ids = _world_turns()
    _settings(fixed=(ids["same"], ids["diff"]))
    for body in ({"exclude": [ids["hand"]]}, {"exclude": ["1"]}, {"exclude": [True]}, {"exclude": ids["same"]},
                 {"exclude": [], "include": []}, {"exclude": [ids["same"]], "include": [ids["same"]]},
                 {"exclude": [ids["same"]], "clear": True}):
        with pytest.raises(evals.EvalError) as refused:
            evals_repeat.fix_set(db_session, world.admin, body, NOW)
        assert refused.value.code == "EVAL_SHAPE", body
    assert evals.read_eval_settings(db_session).excluded_ids == ()
    _change(world, {"exclude": [ids["same"]]})
    line = db_session.query(SecurityLog).filter(SecurityLog.action == evals_repeat.AUDIT_SET_EXCLUDED).one()
    assert line.detail == {"excluded": [ids["same"]], "included": [], "count": 1}
    assert "합성" not in json.dumps(line.detail, ensure_ascii=False)


def test_a_malformed_excluded_list_reads_as_the_default(world):
    for bad in ("1,2", ["1"], [0]):
        db_session.merge(SystemSetting(setting_key=evals.SETTINGS_KEY, setting_value={
            "cap_usd": "100", "past_size": 3, "risk_size": 0, "past_target_pct": 50, "excluded_ids": bad}))
        db_session.commit()
        assert evals.read_eval_settings(db_session) == evals.EvalSettings(), bad


def test_fixing_or_unfixing_resets_the_excluded_list(world):
    ids = _world_turns()
    _settings(fixed=(ids["same"], ids["diff"], ids["hand"]))
    _change(world, {"exclude": [ids["hand"]]})
    assert evals.read_eval_settings(db_session).excluded_ids == (ids["hand"],)
    assert _change(world, {})["excluded_ids"] == []  # [지금 문제로 고정]
    _change(world, {"exclude": [ids["diff"]]})
    assert _change(world, {"clear": True})["excluded_ids"] == []  # [고정 풀기]
