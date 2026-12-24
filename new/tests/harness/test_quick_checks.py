"""규칙 시험 · ruff 만 돌리는 길(tools/harness/quick_checks.py)과 개발용 꾸러미의 약속."""
from __future__ import annotations

import re
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "harness"))

import quick_checks as qc  # noqa: E402

RULE = "tests/test_rule.py"


@pytest.mark.parametrize("docs_only, broken, ran", [
    (False, "", ["pytest", "ruff"]), (True, "", ["pytest"]), (False, "pytest", ["pytest"]), (False, "ruff", ["pytest", "ruff"]),
])
def test_it_runs_the_rule_tests_then_ruff_and_stops_at_a_failure(tmp_path, monkeypatch, docs_only, broken, ran):
    (tmp_path / "tools" / "harness").mkdir(parents=True)
    (tmp_path / qc.SELECT).write_text("", encoding="utf-8")
    calls = []

    def fake(command, **kw):
        assert kw["cwd"] == str(tmp_path) and kw["env"]["FOMS_SMOKE_COMMITTED"] == "1"
        if command[1] == qc.SELECT:
            return subprocess.CompletedProcess(command, 0, ("# docs-only\n" if docs_only else "") + RULE + "\n", "")
        calls.append(command)
        return subprocess.CompletedProcess(command, int(command[2] == broken))

    monkeypatch.setattr(qc.subprocess, "run", fake)
    assert qc.quick_checks(str(tmp_path)) == int(bool(broken))
    assert [c[2] for c in calls] == ran
    assert RULE in calls[0] and "--noconftest" in calls[0]


def test_another_kind_of_repository_is_left_alone(tmp_path):
    assert qc.quick_checks(str(tmp_path)) == 0


def test_the_app_does_not_use_a_dev_only_package():
    """운영 이미지에는 개발용 꾸러미가 없다. PC 와 CI 에는 있어서 앱이 불러 써도 다른 시험은 통과하고 운영에서만 깨진다."""
    dev = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["dependency-groups"]["dev"]
    modules = "|".join(re.escape(name.split("==")[0].replace("-", "_")) for name in dev)
    imports = re.compile(rf"^\s*(?:import|from)\s+(?:{modules})\b", re.MULTILINE)
    app = [ROOT / "app.py", ROOT / "models.py", ROOT / "db.py", *(ROOT / "foms").rglob("*.py")]
    assert dev and not [p.relative_to(ROOT).as_posix() for p in app if imports.search(p.read_text(encoding="utf-8", errors="replace"))]
