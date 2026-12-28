"""손으로 확인할 때 쓰는 `smoke_select.py --run` — 고른 시험만 돌리고, 앱 시험 전부는 푸시에 맡긴다.

설계서: docs/specs/2026-12-23-push-faster-2_SPEC.md §나. 고르는 규칙 자체는 test_smoke_select.py · test_smoke_reach.py.
"""
from __future__ import annotations

import importlib.util
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


def _load():
    spec = importlib.util.spec_from_file_location("smoke_select_run_under_test", ROOT / "tools/harness/smoke_select.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


sel = _load()
FILES = {
    "tests/conftest.py": "from tests import _seed_kit\n",
    "tests/_seed_kit.py": "",
    "tests/domains/test_kit.py": "import _seed_kit\n",
    "tests/domains/test_other.py": "def test_x(): pass\n",
}


def pick(tmp_path: Path, changed: str, by_hand: bool) -> tuple[set[str], str]:
    for rel, text in FILES.items():
        path = tmp_path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    res = sel.select([changed], tmp_path, {}, skip_broad=by_hand)
    return set(res["tests"]), "\n".join(res["notes"])


@pytest.mark.parametrize("changed, by_hand_tests", [
    ("tests/conftest.py", set()),
    ("tests/_seed_kit.py", {"tests/domains/test_kit.py"}),
])
def test_a_file_that_reaches_every_test_is_left_to_the_push(tmp_path, changed, by_hand_tests):
    everything = {"tests/domains/test_kit.py", "tests/domains/test_other.py"}
    assert pick(tmp_path, changed, by_hand=False)[0] == everything
    tests, notes = pick(tmp_path, changed, by_hand=True)
    assert tests == by_hand_tests
    assert f"{changed} 는 앱 시험 전부에 닿는 파일이라 뺐다" in notes


@pytest.fixture
def ran(monkeypatch):
    """pytest 를 띄우는 대신 (명령, 목록 파일에 적힌 시험, 환경)을 적는다. 종료 코드는 5."""
    calls: list[tuple[list[str], list[str], dict[str, str]]] = []

    def fake(cmd, cwd, env):
        calls.append((cmd, Path(cmd[2]).read_text(encoding="utf-8").split(), env))
        return subprocess.CompletedProcess(cmd, 5)

    monkeypatch.setattr(sel.subprocess, "run", fake)
    return calls


def result(count: int) -> dict:
    tests = [f"tests/domains/test_{n}.py" for n in range(count)]
    return {"changed": 1, "tests": tests, "pool": 99, "cpu_seconds": 1, "total_seconds": 9, "ratio": 0.1,
            "est_wall_seconds": 1, "why": {}, "notes": []}


@pytest.mark.parametrize("extra, split", [(0, False), (1, True)], ids=["few", "many"])
def test_run_uses_the_push_rule_for_splitting_and_passes_the_exit_code(ran, extra, split):
    res = result(sel.ONE_PROCESS_FILES + extra)
    assert sel.run_picked(res) == 5
    [(cmd, listed, env)] = ran
    assert listed == res["tests"]
    assert (cmd[-4:] == ["-n", "auto", "--dist", "loadfile"]) is split and ("-n" in cmd) is split
    assert env["FOMS_RUN_ALL"] == "1"  # 관계있는 것만 골랐으니 전체 시험 막기에 걸리지 않는다


def test_run_with_nothing_picked_does_not_start_pytest(ran, capsys):
    assert sel.run_picked(result(0)) == 0
    assert ran == []
    assert "돌릴 시험이 없습니다" in capsys.readouterr().out


def test_run_flag_drops_broad_files_and_returns_the_exit_code(monkeypatch):
    seen: list[bool] = []
    monkeypatch.setattr(sel, "select", lambda changed, sources, skip_broad, **_: seen.append(skip_broad) or {**result(1), "full": False})
    monkeypatch.setattr(sel, "run_picked", lambda res: 5)
    assert sel.main(["--run", "--paths", "app.py"]) == 5
    assert seen == [True]
