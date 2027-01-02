"""주간 고침 제안의 실패 갈래와 설정 저장이 겹치는 갈래를 옛 함수와 새 함수에 똑같이 태워 견준다."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from sqlalchemy.exc import IntegrityError

from foms.core.settings import SettingConflictError
from tests.areas.assistant.old_and_new import outcome
from tests.areas.assistant.test_quiet_learning import NOW, boom, both, note, sides


@pytest.mark.parametrize("error", ["BrainError", "MaskLeak"])
def test_a_failed_clash_judgement_keeps_nothing(monkeypatch, caplog, error):
    def stubs(module, _log):
        exc = module.BrainError("code_x") if error == "BrainError" else module.MaskLeak({"phone": 1})
        return {"judge_params": lambda *_a, **_k: {}, "_knowledge_lines": lambda _k: "", "call_learning": boom(exc)}

    def run(module, session):
        return module._judge(session, [{"print": "p1"}], None, cfg=None, now=NOW, client=None)

    assert both(monkeypatch, caplog, "weekly_fix", run, stubs)[0][0] == "답"


def test_a_masking_leak_halts_before_the_call(monkeypatch, caplog):
    def stubs(module, log):
        return {"load_approved": lambda *_a: "지식", "build_params": boom(module.MaskLeak({"phone": 1})),
                "call_learning": note(log, "불렀다")}

    def run(module, session):
        counts: dict = {}
        module._propose(session, [], cfg=None, now=NOW, client=None, counts=counts)
        return counts

    assert both(monkeypatch, caplog, "weekly_fix", run, stubs)[0][0] == "답"


def test_a_brain_error_during_the_week_is_counted(monkeypatch, caplog):
    def stubs(module, log):
        group = SimpleNamespace(cases=())
        return {"in_window": lambda _n: True, "off_reason": lambda *_a: (None, "설정"), "week_id": lambda _n: "w1",
                "claim_week": lambda *_a: True, "collect_groups": lambda *_a, **_k: [group],
                "image_mode": lambda _c: module.PHOTOS_OFF, "evidence_ok": lambda _c: True,
                "with_talks": lambda ready, *_a, **_k: ready,
                "_propose": boom(module.BrainError("code_x"))}

    def run(module, session):
        return module.run_weekly_fix(session, now=NOW)

    assert both(monkeypatch, caplog, "weekly_fix", run, stubs)[0][0] == "답"


def test_proposals_already_seen_are_not_written(monkeypatch, caplog):
    def stubs(_module, log):
        return {"_locked": lambda _s: "줄", "_doc": lambda _r: {"rejected": ["p1"], "proposals": []},
                "_put": note(log, "put")}

    def run(module, session):
        return module.add_proposals(session, [{"print": "p1"}])

    assert both(monkeypatch, caplog, "weekly_fix_store", run, stubs)[0][0] == "답"


# ── 설정 저장이 겹칠 때 ──────────────────────────────────────────────────
class _Nested:
    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        return False


def test_two_first_saves_at_once_report_the_same_version(monkeypatch):
    """줄이 없다고 보고 쓰는 사이에 다른 쪽이 먼저 만들었다. 둘 다 먼저 만든 쪽의 버전을 돌려줘야 한다."""
    old, new = sides("settings")
    session = SimpleNamespace(begin_nested=_Nested, add=lambda _row: None,
                              flush=boom(IntegrityError("x", {}, Exception("dup"))),
                              get=lambda *_a, **_k: SimpleNamespace(version=3))
    monkeypatch.setattr(new, "write_setting", boom(SettingConflictError(3)))
    was = outcome(old._put_value, session, None, {})
    now = outcome(new._put_value, session, {}, 0)
    assert was == now and was[0] == "오류"
    for module, call in ((old, lambda: old._put_value(session, None, {})), (new, lambda: new._put_value(session, {}, 0))):
        with pytest.raises(module.SettingsConflictError) as caught:
            call()
        assert caught.value.current_version == 3
