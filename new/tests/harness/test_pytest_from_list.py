"""목록 파일로 pytest 부르기(tools/harness/pytest_from_list.py) — 설계서 docs/specs/2026-12-22-push-faster_SPEC.md §2.2."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RUNNER = ROOT / "tools/harness/pytest_from_list.py"
WINDOWS_COMMAND_LIMIT = 32_767


def run(tmp_path: Path, tests: list[Path], *options: str, encoding: str = "utf-8") -> subprocess.CompletedProcess[str]:
    listed = tmp_path / "목록.txt"
    listed.write_text("".join(f"{t}\n" for t in tests), encoding=encoding)
    # --noconftest · cacheprovider 끄기: 임시 시험이 이 저장소의 앱과 .pytest_cache 를 건드리지 않게.
    return subprocess.run(
        [sys.executable, str(RUNNER), str(listed), "-q", "--noconftest", "-p", "no:cacheprovider", *options],
        cwd=tmp_path, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120,
    )


def write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def test_runs_only_the_listed_files_from_the_repo_root(tmp_path):
    listed = write(tmp_path / "한글 폴더" / "test_listed.py", (
        "import os, sys\n"
        "from pathlib import Path\n"
        f"ROOT = Path({str(ROOT)!r})\n"
        "def test_starts_like_python_m_pytest():\n"
        "    assert Path.cwd() == ROOT\n"
        "    assert ROOT in [Path(p) for p in sys.path if p]\n"
        "    assert ROOT / 'tools/harness' not in [Path(p) for p in sys.path if p]\n"
    ))
    write(tmp_path / "한글 폴더" / "test_not_listed.py", "def test_no(): raise AssertionError('목록에 없는 시험이 돌았다')\n")
    done = run(tmp_path, [listed], encoding="utf-8-sig")
    assert done.returncode == 0, done.stdout + done.stderr
    assert "1 passed" in done.stdout


def test_hands_back_the_exit_code_of_pytest(tmp_path):
    failing = write(tmp_path / "test_red.py", "def test_red(): assert False\n")
    assert run(tmp_path, [failing]).returncode == 1
    assert run(tmp_path, [tmp_path / "test_gone.py"]).returncode == 4  # 없는 파일


def test_an_empty_list_does_not_turn_into_the_whole_suite(tmp_path):
    done = run(tmp_path, [])
    assert done.returncode == 4
    assert "돌릴 시험이 없다" in done.stderr
    assert "passed" not in done.stdout


def test_takes_a_list_longer_than_a_windows_command_line(tmp_path):
    folder = tmp_path / ("넓은 푸시 " + "x" * 40)
    tests = [write(folder / f"test_{number:03d}_{'y' * 40}.py", "def test_ok(): pass\n") for number in range(300)]
    assert sum(len(str(t)) + 1 for t in tests) > WINDOWS_COMMAND_LIMIT
    done = run(tmp_path, tests)
    assert done.returncode == 0, done.stdout[-2000:] + done.stderr[-2000:]
    assert "300 passed" in done.stdout
