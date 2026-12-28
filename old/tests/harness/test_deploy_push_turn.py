"""deploy_push 가 도는 차례 — 규칙 검사는 줄 없이, 고른 시험부터 올리기까지는 큰 시험 차례 하나로.

설계서 docs/specs/2026-12-23-push-faster-2_SPEC.md §3.2. 줄 서기 자체는 test_push_first_queue.py 가 본다.
"""
from __future__ import annotations

import json
import os
import subprocess
import types
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import pytest
from deploy_push_support import (  # noqa: F401 — world 는 pytest 장치
    commit,
    dp,
    foreign,
    git,
    origin_head,
    own,
    run,
    world,
)


class Trip:
    """지나간 일을 차례대로 적는다. `meanwhile` 은 차례를 기다리는 사이에 벌어진 일이다."""

    def __init__(self, w: dict[str, Path], meanwhile: Callable[[], Any] = lambda: None, fails_at: str = "") -> None:
        self.world, self.meanwhile, self.fails_at = w, meanwhile, fails_at
        self.steps: list[str] = []
        self.pushed_inside = False

    def smoke(self, root: str, stage: str) -> int:
        self.steps.append(stage)
        return int(stage == self.fails_at)

    @contextmanager
    def turn(self, root: str) -> Iterator[None]:
        self.meanwhile()
        self.steps.append("차례")
        before = origin_head(self.world)
        try:
            yield
        finally:
            self.pushed_inside = origin_head(self.world) != before
            self.steps.append("넘김")

    def go(self, **kw: Any) -> int:
        return run(self.world, skip_smoke=False, smoke=self.smoke, turn=self.turn, **kw)


def _someone_pushes(w: dict[str, Path], name: str = "o.txt") -> None:
    commit(w["other"], name, "other\n")
    git(w["other"], "push", "-q", "origin", "deploy")


def test_규칙_검사는_차례를_받기_전에_돌고_올린_뒤에_차례를_넘긴다(world: dict[str, Path]) -> None:
    commit(world["me"], "m.txt", "mine\n")
    trip = Trip(world)
    assert trip.go() == 0
    assert trip.steps == ["rules", "차례", "tests", "넘김"]
    assert trip.pushed_inside


def test_기다리는_사이_deploy_가_바뀌면_맞추고_규칙_검사를_다시_한다(world: dict[str, Path]) -> None:
    commit(world["me"], "m.txt", "mine\n")
    trip = Trip(world, meanwhile=lambda: _someone_pushes(world))
    assert trip.go() == 0
    assert trip.steps == ["rules", "차례", "rules", "tests", "넘김"]
    assert origin_head(world) == git(world["me"], "rev-parse", "HEAD")


def test_규칙_검사가_도는_사이_생긴_커밋도_규칙_검사를_거친다(world: dict[str, Path]) -> None:
    commit(world["me"], "m.txt", "mine\n")
    trip = Trip(world)

    def smoke(root: str, stage: str) -> int:
        if not trip.steps:
            commit(world["me"], "late.txt", "검사 도중 커밋\n")
        return trip.smoke(root, stage)

    assert run(world, skip_smoke=False, smoke=smoke, turn=trip.turn) == 0
    assert trip.steps == ["rules", "차례", "rules", "tests", "넘김"]


def test_기다리는_사이_부딪히게_됐으면_시험을_돌기_전에_멈춘다(world: dict[str, Path]) -> None:
    commit(world["me"], "a.txt", "mine\n")
    trip = Trip(world, meanwhile=lambda: _someone_pushes(world, "a.txt"))
    assert trip.go() == dp.EXIT_REBASE_CONFLICT
    assert trip.steps == ["rules", "차례", "넘김"]


@pytest.mark.parametrize("stage, steps", [("rules", ["rules"]), ("tests", ["rules", "차례", "tests", "넘김"])])
def test_어느_단계든_실패하면_올리지_않고_차례를_넘긴다(world: dict[str, Path], stage: str, steps: list[str]) -> None:
    before = origin_head(world)
    commit(world["me"], "m.txt", "mine\n")
    trip = Trip(world, fails_at=stage)
    assert trip.go() == 1
    assert trip.steps == steps
    assert origin_head(world) == before


def test_기다리는_사이_남의_커밋이_섞이면_시험을_돌기_전에_멈춘다(world: dict[str, Path]) -> None:
    commit(world["me"], "m.txt", "mine\n")
    mixed: list[str] = []
    trip = Trip(world, meanwhile=lambda: mixed.append("섞임"))
    assert trip.go(classify=lambda *a: (foreign if mixed else own)(*a)) == 3
    assert trip.steps == ["rules", "차례", "넘김"]


def test_시험을_건너뛰면_차례도_받지_않는다(world: dict[str, Path]) -> None:
    commit(world["me"], "m.txt", "mine\n")
    trip = Trip(world)
    assert run(world, skip_smoke=True, smoke=trip.smoke, turn=trip.turn) == 0
    assert trip.steps == []


# --- 차례를 받을지 정하기 ------------------------------------------------------------------------
@pytest.mark.parametrize("count, taken", [(0, []), (8, []), (9, ["picked"]), (700, ["picked"]), (701, ["whole"]), (None, ["whole"])])
def test_적게_고른_푸시는_줄을_서지_않는다(monkeypatch: pytest.MonkeyPatch, count: int | None, taken: list[str]) -> None:
    turns: list[str] = []

    @contextmanager
    def push_turn(need: str) -> Iterator[None]:
        turns.append(need)
        yield

    monkeypatch.setattr(dp, "_picked_count", lambda root: count)
    monkeypatch.setattr(dp, "_load", lambda *a: types.SimpleNamespace(push_turn=push_turn, PICKED_RUN_GB="picked", WHOLE_RUN_GB="whole"))
    with dp.big_run_turn("."):
        pass
    assert turns == taken


def test_고른_수는_규칙_시험을_빼고_세고_못_고르면_전체로_본다(monkeypatch: pytest.MonkeyPatch) -> None:
    answers = [
        types.SimpleNamespace(returncode=0, stdout=json.dumps({"tests": ["a", "b"], "after_rules": 1}) + "\n"),
        types.SimpleNamespace(returncode=1, stdout=json.dumps({"tests": [], "after_rules": 0})),
        types.SimpleNamespace(returncode=0, stdout=""),
    ]
    monkeypatch.delenv("FOMS_SMOKE_FULL", raising=False)
    monkeypatch.setattr(dp.subprocess, "run", lambda *a, **kw: answers.pop(0))
    assert [dp._picked_count(".") for _ in range(3)] == [1, None, None]
    monkeypatch.setenv("FOMS_SMOKE_FULL", "1")
    assert dp._picked_count(".") is None


def test_진짜_고르기_도구가_그_수를_알려_준다() -> None:
    root = Path(__file__).resolve().parents[2]
    out = subprocess.run(
        [dp.sys.executable, str(root / "tools/harness/smoke_select.py"), "--json", "--paths", "docs/AI_STATUS.md"],
        cwd=root, capture_output=True, text=True, encoding="utf-8", check=True, env={**os.environ, "PYTHONUTF8": "1"},
    )
    res = json.loads(out.stdout.splitlines()[-1])
    assert 0 < res["after_rules"] < len(res["tests"]) and res["after_rules"] <= dp.ONE_PROCESS_FILES  # 상태 문서만 고친 푸시는 줄을 안 선다


def test_smoke_는_단계를_넘기고_안에서는_줄을_서지_않는다(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: dict[str, Any] = {}

    def fake(cmd: list[str], **kw: Any) -> Any:
        seen.update(cmd=cmd, env=kw["env"])
        return types.SimpleNamespace(returncode=5)

    monkeypatch.setattr(dp.subprocess, "run", fake)
    assert dp.run_smoke("somewhere", "tests") == 5
    assert seen["cmd"][-2:] == ["-Stage", "tests"]
    assert seen["env"]["FOMS_PYTEST_NO_LOCK"] == "1" and seen["env"]["FOMS_SMOKE_COMMITTED"] == "1"


# --- 연결이 끊겼을 때 -----------------------------------------------------------------------------
@pytest.mark.parametrize("landed", [False, True], ids=["못 감", "갔는데 답만 끊김"])
def test_연결이_끊기면_다시_올린다(world: dict[str, Path], monkeypatch: pytest.MonkeyPatch, landed: bool) -> None:
    real, tries = dp._git, []

    def flaky(root: str, *args: str) -> Any:
        if args[0] != "push":
            return real(root, *args)
        tries.append(args)
        if len(tries) > 1:
            return real(root, *args)
        if landed:
            real(root, *args)
        return subprocess.CompletedProcess(args, 128, "", "fatal: unable to access 'https://…': Empty reply from server\n")

    monkeypatch.setattr(dp, "_git", flaky)
    monkeypatch.setattr(dp, "NETWORK_PAUSE_S", 0)
    sha = commit(world["me"], "m.txt", "mine\n")
    assert run(world) == 0
    assert origin_head(world) == sha
    assert len(tries) == (1 if landed else 2)


@pytest.mark.parametrize("message, tries, code", [("Empty reply from server", 2, 0), ("Authentication failed", 1, 1)])
def test_받아_오다_끊기면_다시_받는다(
    world: dict[str, Path], monkeypatch: pytest.MonkeyPatch, message: str, tries: int, code: int,
) -> None:
    real, fetches = dp._git, []

    def flaky(root: str, *args: str) -> Any:
        if args[0] == "fetch":
            fetches.append(args)
            if len(fetches) == 1:
                return subprocess.CompletedProcess(args, 128, "", f"fatal: unable to access 'https://…': {message}\n")
        return real(root, *args)

    monkeypatch.setattr(dp, "_git", flaky)
    monkeypatch.setattr(dp, "NETWORK_PAUSE_S", 0)
    assert dp.sync_with_deploy(str(world["me"])) == code
    assert len(fetches) == tries
