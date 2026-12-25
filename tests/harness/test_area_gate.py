# smoke-select: repo-guard
"""구역의 확인을 한 번에 돌리는 도구는, 하나라도 실패하면 실패라고 하고 까닭을 원문 그대로 남긴다."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from tools.qa import area_gate

Said = pytest.CaptureFixture[str]


class Gate:
    """확인 도구 자리에 짧은 스크립트를 둔 작은 저장소."""

    def __init__(self, root: Path) -> None:
        self.root, self.out = root / "repo", root / "logs"
        (self.root / "foms/areas/sample").mkdir(parents=True)

    def tool(self, path: str, code: str) -> None:
        where = self.root / path
        where.parent.mkdir(parents=True, exist_ok=True)
        where.write_text(code, encoding="utf-8")

    def run(self, *words: str, areas: tuple[str, ...] = ("sample",)) -> int:
        return area_gate.main([*areas, "--out", str(self.out), *words], self.root)

    def log(self, name: str) -> list[str]:
        return (self.out / f"{name}.log").read_text(encoding="utf-8").splitlines()


@pytest.fixture
def gate(tmp_path: Path) -> Gate:
    gate = Gate(tmp_path)
    gate.tool("ruff.toml", "lint.select = ['F']\n")
    gate.tool("tools/qa/clean_area.py", "import sys\nprint('모두 지킴', *sys.argv[1:])\n")
    return gate


def test_all_passing_checks_exit_zero(gate: Gate, capsys: Said) -> None:
    assert gate.run("--only", "clean_area,ruff") == 0
    assert gate.log("clean_area")[-1] == "모두 지킴 sample"
    said = capsys.readouterr().out.splitlines()
    assert said[-1] == "통과 2 · 실패 0 · 도구 없음 0 · 건너뜀 12"


def test_one_really_failing_check_fails_the_gate_and_the_rest_still_run(gate: Gate, capsys: Said) -> None:
    gate.tool("wrong.py", "import os\n")
    assert gate.run("--only", "ruff,clean_area", "--jobs", "1") == 1
    assert "1 fixable" in gate.log("ruff")[-1]
    said = capsys.readouterr().out
    assert "F401" in said, "로그의 끝을 화면에도 보여 준다"
    assert "ruff · 실패" in said
    assert "clean_area · 통과" in said


def test_a_failure_in_an_early_stage_does_not_stop_the_later_ones(gate: Gate) -> None:
    gate.tool("tools/qa/clean_area.py", "raise SystemExit('어긴 곳 하나')\n")
    gate.tool("tools/qa/area_tests.py", "print('옛 코드 통과 · 새 코드 통과')\n")
    assert gate.run("--only", "clean_area,area_tests") == 1
    assert gate.log("clean_area")[-1] == "어긴 곳 하나"
    assert gate.log("area_tests")[-1] == "옛 코드 통과 · 새 코드 통과"


def test_in_step_may_be_missing_but_other_tools_may_not(gate: Gate, capsys: Said) -> None:
    assert gate.run("--only", "in_step") == 0
    assert "in_step · 도구 없음" in capsys.readouterr().out
    assert gate.run("--only", "area_tests") == 1
    gate.tool("tools/qa/in_step.py", "raise SystemExit(1)\n")
    assert gate.run("--only", "in_step") == 1


def test_a_program_that_is_not_installed_fails(gate: Gate, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(area_gate.shutil, "which", lambda name: None)
    assert gate.run("--only", "npm_test") == 1
    assert gate.log("npm_test")[-1] == "npm 를 찾지 못했습니다"


def test_tests_wait_for_the_build(gate: Gate) -> None:
    """화면 시험은 만든 묶음을 읽는다. 함께 돌리면 만들다 만 것을 읽는다."""
    package = {"scripts": {"build": "python build.py", "test": "python read.py"}}
    gate.tool("package.json", json.dumps(package))
    gate.tool("build.py", "import pathlib, time\ntime.sleep(1)\npathlib.Path('built').write_text('')\n")
    gate.tool("read.py", "import pathlib, sys\nsys.exit(not pathlib.Path('built').exists())\n")
    assert gate.run("--only", "npm_test,npm_build", "--jobs", "3") == 0


def test_compare_runs_only_when_asked_and_once_per_area(gate: Gate) -> None:
    (gate.root / "frontend/second").mkdir(parents=True)
    gate.tool("tools/qa/compare_area.py", "import sys\nprint('견줌', sys.argv[1])\nsys.exit(sys.argv[1] == 'sample')\n")
    everything_else = ",".join(name for name in area_gate.NAMES if name not in ("clean_area", "compare"))
    assert gate.run("--skip", everything_else, areas=("sample", "second")) == 0
    assert not (gate.out / "compare.log").exists()
    assert gate.run("--skip", everything_else, "--compare", areas=("sample", "second")) == 1
    assert [line for line in gate.log("compare") if not line.startswith("$")] == ["견줌 sample", "견줌 second"]


def test_notes_in_the_logs_are_gathered_at_the_end(gate: Gate, capsys: Said) -> None:
    gate.tool("tools/qa/moved_same.py", "print('[알림] 견줄 표가 없습니다')\n")
    assert gate.run("--only", "same_code") == 0
    assert "알림\n  same_code: 견줄 표가 없습니다\n" in capsys.readouterr().out


def test_an_unknown_area_is_wrong_use(gate: Gate, capsys: Said) -> None:
    assert gate.run(areas=("sample", "nowhere")) == 2
    assert "없는 구역: nowhere" in capsys.readouterr().out


@pytest.mark.parametrize(("words", "said"), [
    (["--only", "clean"], "모르는 확인: clean"),
    (["--skip", "ruf"], "모르는 확인: ruf"),
    (["--only", "ruff", "--skip", "ruff"], "하나도 없습니다"),
    (["--tables", "."], "이 구역의 표가 없습니다"),
    (["--jobs", "0"], "--jobs 는 1 이상"),
])
def test_wrong_use_is_told_apart_from_failure(gate: Gate, capsys: Said, words: list[str], said: str) -> None:
    assert gate.run(*words) == 2
    assert said in capsys.readouterr().out
    assert not gate.out.exists()


@pytest.mark.parametrize(("name", "kind"), [("same_template", "html"), ("same_css", "css")])
def test_sheets_are_checked_too(gate: Gate, name: str, kind: str) -> None:
    gate.tool("tools/qa/moved_same.py", f"import sys\nsys.exit(sys.argv[-1] == '{kind}')\n")
    assert gate.run("--only", "same_code,same_script") == 0
    assert gate.run("--only", name) == 1


def test_a_folder_with_only_sheets_is_a_table_folder(gate: Gate) -> None:
    gate.tool("moves/S1.json", json.dumps({"moves": {"templates/sample/page.html": {"from": ["templates/old.html"]}}}))
    assert gate.run("--only", "clean_area", "--tables", str(gate.root / "moves")) == 0
