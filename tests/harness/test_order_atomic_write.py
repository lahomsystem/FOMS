"""작은 상태 파일 바꿔 넣기가 Windows 잠금에 막혀도 다시 시도하고 임시 파일을 남기지 않는다(2026-12-12 bash_pre 고장)."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "harness"))
sys.path.insert(0, str(ROOT / ".claude" / "hooks" / "orderkeep"))

import order_ledger as ol  # noqa: E402
import edits  # noqa: E402


def _flaky_replace(fail_times: int):
    real = os.replace
    calls = {"n": 0}

    def fake(src, dst):
        calls["n"] += 1
        if calls["n"] <= fail_times:
            raise PermissionError(5, "액세스가 거부되었습니다")
        return real(src, dst)

    return fake, calls


def test_dump_json_retries_transient_lock(tmp_path, monkeypatch):
    fake, calls = _flaky_replace(3)
    monkeypatch.setattr(ol.os, "replace", fake)
    monkeypatch.setattr(ol.time, "sleep", lambda s: None)
    target = tmp_path / "bash_pre" / "toolu_x.json"
    edits.dump_json(target, {"a": 1})
    assert json.loads(target.read_text(encoding="utf-8")) == {"a": 1}
    assert calls["n"] == 4
    assert not list(target.parent.glob("*.tmp"))


def test_permanent_lock_leaves_no_tmp(tmp_path, monkeypatch):
    fake, _ = _flaky_replace(10_000)
    monkeypatch.setattr(ol.os, "replace", fake)
    monkeypatch.setattr(ol.time, "sleep", lambda s: None)
    target = tmp_path / "s.json"
    with pytest.raises(PermissionError):
        edits.dump_json(target, {"a": 1})
    assert not list(tmp_path.glob("*.tmp"))
