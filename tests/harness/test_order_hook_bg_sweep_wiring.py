"""훅 배분기가 대화 끝 · 판정 일꾼 끝에서도 뒤로 보낸 명령의 끝 알림을 줍는지 본다."""

from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools" / "harness"))
sys.path.insert(0, str(REPO / ".claude" / "hooks"))

import order_hook  # noqa: E402
from orderkeep import edits_bash  # noqa: E402


def test_turn_end_and_judge_stop_carry_bg_sweep():
    for name in ("turn_end", "judge_stop"):
        fns = [fn for _dev, fn in order_hook.HOOKS[name]]
        assert order_hook._bg_sweep in fns, name


def test_bg_sweep_passes_transcript_and_session(monkeypatch):
    seen = []
    monkeypatch.setattr(edits_bash, "bg_sweep", lambda sid, tp, commits: seen.append((sid, tp, callable(commits))))
    order_hook._bg_sweep({"session_id": "abc", "transcript_path": "C:/x.jsonl"})
    assert seen == [("abc", "C:/x.jsonl", True)]


def test_bg_sweep_without_transcript_does_nothing(monkeypatch):
    seen = []
    monkeypatch.setattr(edits_bash, "bg_sweep", lambda *a: seen.append(a))
    assert order_hook._bg_sweep({"session_id": "abc"}) is None
    assert seen == []
