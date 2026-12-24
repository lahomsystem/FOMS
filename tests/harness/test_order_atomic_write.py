"""작은 상태 파일 바꿔 넣기가 Windows 잠금에 막혀도 다시 시도하고 임시 파일을 남기지 않는다(2026-12-12 bash_pre 고장)."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "harness"))

import atomic_replace as ar  # noqa: E402
import hook_log_utils as hlu  # noqa: E402
import order_ledger as ol  # noqa: E402
import order_root  # noqa: E402
import session_commit_ledger as scl  # noqa: E402


def _flaky_replace(fail_times: int):
    real = os.replace
    calls = {"n": 0}

    def fake(src, dst):
        calls["n"] += 1
        if calls["n"] <= fail_times:
            raise PermissionError(5, "액세스가 거부되었습니다")
        return real(src, dst)

    return fake, calls


def _no_sleep(monkeypatch):
    monkeypatch.setattr(ar, "_is_windows", lambda: True)
    sleeps: list[float] = []
    monkeypatch.setattr(ar.time, "sleep", sleeps.append)
    return sleeps


def test_ledger_write_retries_a_short_lock(tmp_path, monkeypatch):
    """말씀 장부와 끝 표시를 바꿔 넣는 길(`order_ledger.atomic_write`)도 짧은 잠금은 기다렸다가 넣는다."""
    _no_sleep(monkeypatch)
    fake, calls = _flaky_replace(3)
    monkeypatch.setattr(ar.os, "replace", fake)
    target = tmp_path / "_heads" / "owner.jsonl.head"
    ol.atomic_write(target, '{"n":1}\n')
    assert calls["n"] == 4 and target.read_text(encoding="utf-8") == '{"n":1}\n'
    assert not list(target.parent.glob("*.tmp"))


def test_ledger_write_that_stays_locked_raises_and_leaves_no_tmp(tmp_path, monkeypatch):
    _no_sleep(monkeypatch)
    fake, _ = _flaky_replace(10_000)
    monkeypatch.setattr(ar.os, "replace", fake)
    with pytest.raises(PermissionError):
        ol.atomic_write(tmp_path / "owner.jsonl.head", "{}")
    assert not list(tmp_path.glob("*.tmp"))


def test_replace_succeeds_on_third_try(tmp_path, monkeypatch):
    sleeps = _no_sleep(monkeypatch)
    fake, calls = _flaky_replace(2)
    monkeypatch.setattr(ar.os, "replace", fake)
    src, dst = tmp_path / "a.tmp", tmp_path / "a.json"
    src.write_text("x", encoding="utf-8")
    ar.replace_with_retry(src, dst)
    assert calls["n"] == 3 and len(sleeps) == 2
    assert dst.read_text(encoding="utf-8") == "x"


def test_replace_gives_up_within_one_second_and_raises(tmp_path, monkeypatch):
    sleeps = _no_sleep(monkeypatch)
    fake, calls = _flaky_replace(10_000)
    monkeypatch.setattr(ar.os, "replace", fake)
    with pytest.raises(PermissionError):
        ar.replace_with_retry(tmp_path / "a.tmp", tmp_path / "a.json")
    assert calls["n"] == ar.ATTEMPTS
    assert sum(sleeps) <= 1.0


def test_replace_does_not_retry_permission_error_off_windows(tmp_path, monkeypatch):
    sleeps = _no_sleep(monkeypatch)
    monkeypatch.setattr(ar, "_is_windows", lambda: False)
    fake, calls = _flaky_replace(10_000)
    monkeypatch.setattr(ar.os, "replace", fake)
    with pytest.raises(PermissionError):
        ar.replace_with_retry(tmp_path / "a.tmp", tmp_path / "a.json")
    assert calls["n"] == 1 and sleeps == []


def test_replace_does_not_retry_other_errors(tmp_path, monkeypatch):
    sleeps = _no_sleep(monkeypatch)

    def boom(src, dst):
        raise FileNotFoundError(2, "없음")

    monkeypatch.setattr(ar.os, "replace", boom)
    with pytest.raises(FileNotFoundError):
        ar.replace_with_retry(tmp_path / "a.tmp", tmp_path / "a.json")
    assert sleeps == []


def test_hook_log_write_retries_and_cleans(tmp_path, monkeypatch):
    _no_sleep(monkeypatch)
    fake, calls = _flaky_replace(2)
    monkeypatch.setattr(ar.os, "replace", fake)
    target = str(tmp_path / "log" / "HOOK_LOG.md")
    hlu._atomic_write(target, "줄\n")
    assert calls["n"] == 3 and Path(target).read_text(encoding="utf-8") == "줄\n"
    fake2, _ = _flaky_replace(10_000)
    monkeypatch.setattr(ar.os, "replace", fake2)
    with pytest.raises(PermissionError):
        hlu._atomic_write(target, "또\n")
    assert not list(Path(target).parent.glob("*.tmp"))


def test_session_commit_ledger_save_retries(tmp_path, monkeypatch):
    _no_sleep(monkeypatch)
    fake, calls = _flaky_replace(2)
    monkeypatch.setattr(ar.os, "replace", fake)
    monkeypatch.setattr(scl, "ledger_path", lambda root: str(tmp_path / "led" / "ledger.json"))
    scl.save_ledger(str(tmp_path), {"sessions": {}})
    assert calls["n"] == 3
    assert json.loads((tmp_path / "led" / "ledger.json").read_text(encoding="utf-8")) == {"sessions": {}}


def test_pin_write_retries(tmp_path, monkeypatch):
    _no_sleep(monkeypatch)
    fake, calls = _flaky_replace(2)
    monkeypatch.setattr(ar.os, "replace", fake)
    monkeypatch.setattr(order_root, "_pin_file", lambda sid: tmp_path / "pins" / f"{sid}.pin")
    order_root._write_pin("s1", tmp_path)
    assert calls["n"] == 3 and (tmp_path / "pins" / "s1.pin").read_text(encoding="utf-8") == str(tmp_path)
