"""통째 시험을 손으로 시작하지 못하게 막는 자리(tests/_whole_run_guard.py) — 설계서 docs/specs/2026-12-23-push-faster-2_SPEC.md §3.2."""
from __future__ import annotations

import types
from pathlib import Path

import pytest

from tests import _whole_run_guard as guard

ROOT = Path(__file__).resolve().parents[2]


def config(*args: str, ignore: list[str] | None = None, **options: object) -> types.SimpleNamespace:
    return types.SimpleNamespace(
        args=list(args), invocation_params=types.SimpleNamespace(dir=ROOT), option=types.SimpleNamespace(ignore=ignore, **options))


@pytest.mark.parametrize("args, ignore, what", [
    (["tests"], None, "시험 파일"),
    (["tests"], ["tests/visual", "tests/harness"], "시험 파일"),  # 옛 전체 명령
    (["tests/domains"], None, "시험 파일"),
    (["tests/harness"], None, "하네스 시험"),
    (["tests/harness", "tests/contracts"], None, "하네스 시험"),
])
def test_a_whole_run_by_hand_does_not_start(args, ignore, what):
    with pytest.raises(pytest.UsageError) as refused:
        guard.check(config(*args, ignore=ignore), {})
    said = str(refused.value)
    assert what in said and "smoke_select.py --run" in said and "FOMS_RUN_ALL=1" in said


def test_naming_nearly_every_harness_file_is_the_same_as_the_folder():
    files = sorted(p.relative_to(ROOT).as_posix() for p in guard.HARNESS.rglob("test_*.py"))
    with pytest.raises(pytest.UsageError):
        guard.check(config(*files[: int(len(files) * 0.9)]), {})
    assert guard.check(config(*files[: len(files) // 2]), {}) == len(files) // 2


@pytest.mark.parametrize("env", [{"FOMS_RUN_ALL": "1"}, {"FOMS_PYTEST_PUSH_RUN": "1"}, {"CI": "true"}, {"GITHUB_ACTIONS": "true"}])
def test_pushes_ci_and_an_explicit_yes_go_through(env):
    assert guard.check(config("tests"), env) > guard.MANY_FILES


@pytest.mark.parametrize("option", [{"keyword": "stage"}, {"markexpr": "slow"}, {"lf": True}, {"collectonly": True}])
def test_a_narrowed_run_goes_through(option):
    assert guard.check(config("tests", **option), {}) > guard.MANY_FILES


def test_a_few_files_go_through_and_are_counted_once():
    one = "tests/harness/test_whole_run_guard.py"
    assert guard.check(config(one, f"{one}::test_a_few_files_go_through_and_are_counted_once", "tests/no_such_file.py"), {}) == 1
