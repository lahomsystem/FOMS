"""통째 시험을 손으로 시작하는 일을 막는다 — 설계서 docs/specs/2026-12-23-push-faster-2_SPEC.md §3.2 의 1.

왜: 한 창이 전체 시험을 돌리는 동안 다른 창의 푸시가 모두 기다린다. 넓은 파일을 고친 푸시는 어차피 전체를 돌리고,
CI 는 푸시마다 전체를 돌린다. 막는 것은 시험 파일 700개를 넘게 부르거나 tests/harness 를 통째로 부르는 실행이다.
푸시 시험 · CI · 골라 돌리는 실행(-k · -m · --lf · --collect-only)은 막지 않는다. 꼭 필요하면 FOMS_RUN_ALL=1 을 붙인다.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
HARNESS = ROOT / "tests" / "harness"
RUN_ALL_ENV = "FOMS_RUN_ALL"
MANY_FILES = 700
HARNESS_SHARE = 0.8  # 파일 이름을 죽 적어 거의 다 부르는 것도 통째로 본다
FREE_ENVS = (RUN_ALL_ENV, "FOMS_PYTEST_PUSH_RUN")
NARROWING = ("keyword", "markexpr", "lf", "collectonly")

MESSAGE = """전체 시험은 손으로 돌리지 않습니다({what}). 도는 동안 다른 창의 푸시가 모두 기다립니다.
  고친 파일에 닿는 시험만 돌리려면: python tools/harness/smoke_select.py --run
  전체는 푸시한 뒤 CI 가 돕니다. 여러 화면에 닿는 파일을 고쳤으면 푸시할 때도 한 번 돕니다.
  꼭 지금 전체를 돌려야 하면 앞에 FOMS_RUN_ALL=1 을 붙이세요."""


def called_files(args: Iterable[str], start: Path, ignored: Iterable[str]) -> set[Path]:
    """명령 줄의 경로들이 부르는 시험 파일. 없는 경로는 pytest 가 알려 줄 일이라 넘어간다."""
    skip = [(start / path).resolve() for path in ignored]
    found: set[Path] = set()
    for arg in args:
        path = (start / str(arg).split("::", 1)[0]).resolve()
        if path.is_dir():
            found.update(path.rglob("test_*.py"))
        elif path.is_file():
            found.add(path)
    return {path for path in found if not any(path == s or s in path.parents for s in skip)}


def refusal(files: set[Path], harness_total: int) -> str:
    """막을 까닭. 막지 않으면 빈 글."""
    if len(files) > MANY_FILES:
        return f"시험 파일 {len(files):,}개"
    harness = sum(1 for path in files if HARNESS in path.parents)
    if harness_total and harness >= harness_total * HARNESS_SHARE:
        return f"하네스 시험 {harness}개 전부" if harness == harness_total else f"하네스 시험 {harness_total}개 가운데 {harness}개"
    return ""


def check(config: Any, env: Mapping[str, str]) -> int:
    """부른 시험 파일 수를 돌려준다. 손으로 시작한 통째 실행이면 시작하지 않는다."""
    option = config.option
    files = called_files(config.args, Path(config.invocation_params.dir), getattr(option, "ignore", None) or ())
    free = env.get("CI") or env.get("GITHUB_ACTIONS") or any(env.get(name) == "1" for name in FREE_ENVS)
    if not free and not any(getattr(option, name, None) for name in NARROWING):
        what = refusal(files, sum(1 for _ in HARNESS.rglob("test_*.py")))
        if what:
            raise pytest.UsageError(MESSAGE.format(what=what))
    return len(files)
