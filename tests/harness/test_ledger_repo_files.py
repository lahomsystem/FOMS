# smoke-select: repo-guard
"""장부가 기대는 저장소 파일 — 실행 기록은 git 이 무시하고, 장부를 켜는 방식 파일은 정한 값으로 있는지.

장부 도구만 보는 시험(test_order_ledger · test_pre_command_head_ledger)과 갈라, 이것만 푸시마다 돈다(설계서 2026-12-23 3.1절).
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize("probe", [
    "docs/harness/runtime/tasks/x",
    "docs/harness/runtime/pre_head_0123456789abcdef01234567.json",
])
def test_ledger_files_are_ignored_by_git(probe):
    assert subprocess.run(["git", "check-ignore", "-q", probe], cwd=REPO).returncode == 0


def test_gate_file_initial_values():
    gate = json.loads((REPO / "docs/harness/policy/order_gate.json").read_text(encoding="utf-8"))
    assert gate["mode"] == "log" and gate["mockup_window"] == 3 and gate["brief"] == "start"
