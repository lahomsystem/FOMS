"""deploy_push 가 모든 화면에 닿는 파일을 고친 푸시를 GitHub 에서 먼저 통과시키는 자리.

git 은 임시 저장소에서 진짜로 돌고 gh 는 가짜다. 판정 자체는 test_github_first.py 가 본다.
"""
from __future__ import annotations

import os
import subprocess
import types
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import pytest
from deploy_push_support import (  # noqa: F401 — world 는 pytest 장치
    SID,
    commit,
    dp,
    foreign,
    git,
    origin_head,
    own,
    run,
    world,
)
from github_first_support import CI, NEW_TEST, OLD_TEST, FakeGitHub, broke, first

WIDE = {"after_rules": 2000, "github_first": "models.py (앱 시작 · DB 모델)", "pc_share": ["tests/visual/test_v.py"]}
#: 임시 브랜치를 올리고, PC 는 제 몫만 차례를 쥐고 돌린 뒤 바로 넘기고, 그다음에 GitHub 를 기다린다.
SMOOTH = ["rules", "올림", "차례", "tests(PC 몫)", "넘김", "기다림"]


class Trip:
    """지나간 일을 차례대로 적는다. `while_waiting` 은 GitHub 를 기다리는 사이에 벌어진 일이다."""

    def __init__(self, w: dict[str, Path], while_waiting: Callable[[], Any] = lambda: None, fails_at: str = "") -> None:
        self.world, self.while_waiting, self.fails_at = w, while_waiting, fails_at
        self.steps: list[str] = []
        self.holding = False
        self.hub = FakeGitHub(real_git=self._git)
        self.hub.on_sleep = self._slept

    def _git(self, root: str, *args: str) -> Any:
        if args[0] == "push" and "--delete" not in args:
            self.steps.append("올림")
        return dp._git(root, *args)

    def _slept(self) -> None:
        assert not self.holding, "GitHub 를 기다리는 동안 차례를 쥐고 있습니다"
        if self.steps[-1] != "기다림":
            self.steps.append("기다림")
            self.while_waiting()

    def smoke(self, root: str, stage: str) -> int:
        self.steps.append(stage + ("(PC 몫)" if os.environ.get(first.PC_SHARE_ENV) == "1" else ""))
        return int(self.steps[-1] == self.fails_at)

    @contextmanager
    def turn(self, root: str) -> Iterator[None]:
        self.steps.append("차례")
        self.holding = True
        try:
            yield
        finally:
            self.holding = False
            self.steps.append("넘김")

    def go(self, **kw: Any) -> int:
        kw.setdefault("session_id", SID)
        return run(self.world, skip_smoke=False, smoke=self.smoke, turn=self.turn, outside=self.hub.outside(), **kw)

    def left_on_origin(self) -> str:
        return git(self.world["origin"], "for-each-ref", "--format=%(refname)", "refs/heads/deploy-check")


@pytest.fixture(autouse=True)
def _wide(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in (first.SWITCH_ENV, first.PC_SHARE_ENV, "FOMS_SMOKE_FULL"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(dp, "_selection", lambda root: dict(WIDE))


def _someone_pushes(w: dict[str, Path], name: str = "o.txt") -> None:
    git(w["other"], "pull", "-q", "origin", "deploy")
    commit(w["other"], name, "other\n")
    git(w["other"], "push", "-q", "origin", "deploy")


def test_임시_브랜치에서_통과한_커밋을_그대로_올린다(world: dict[str, Path], capsys: pytest.CaptureFixture[str]) -> None:
    sha = commit(world["me"], "models.py", "mine\n")
    trip = Trip(world)
    assert trip.go() == 0
    assert trip.steps == SMOOTH
    assert origin_head(world) == sha and trip.left_on_origin() == ""
    out = capsys.readouterr().out
    assert "perf-gate" in out and sha in out and "이미 통과" in out  # 다 본 검사를 다시 기다리라고 하지 않는다
    assert "ci_watch.py" not in out


def test_기다리는_사이_deploy_가_바뀌면_맞추고_규칙과_갈래_검사를_다시_한다(
    world: dict[str, Path], capsys: pytest.CaptureFixture[str],
) -> None:
    sha = commit(world["me"], "models.py", "mine\n")
    trip = Trip(world, while_waiting=lambda: _someone_pushes(world))
    assert trip.go() == 0
    assert trip.steps == [*SMOOTH, "rules", "heads"]
    assert origin_head(world) == git(world["me"], "rev-parse", "HEAD") != sha
    assert "ci_watch.py" in capsys.readouterr().out  # 새로 만들어진 커밋은 아직 검사하지 않았다


@pytest.mark.parametrize("stage", ["rules", "heads"])
def test_다시_한_검사가_깨지면_올리지_않는다(world: dict[str, Path], stage: str) -> None:
    commit(world["me"], "models.py", "mine\n")
    trip = Trip(world, while_waiting=lambda: (_someone_pushes(world), setattr(trip, "fails_at", stage)))
    assert trip.go() == 1
    assert git(world["origin"], "log", "-1", "--format=%s", "--", "models.py") == ""


def test_기다리는_사이_부딪히게_됐으면_멈춘다(world: dict[str, Path]) -> None:
    commit(world["me"], "a.txt", "mine\n")
    trip = Trip(world, while_waiting=lambda: _someone_pushes(world, "a.txt"))
    assert trip.go() == dp.EXIT_REBASE_CONFLICT
    assert trip.left_on_origin() == ""


def test_기다리는_사이_이_폴더에_생긴_커밋은_시험_없이_올라가지_않는다(world: dict[str, Path]) -> None:
    before = origin_head(world)
    commit(world["me"], "models.py", "mine\n")
    trip = Trip(world, while_waiting=lambda: commit(world["me"], "late.txt", "기다리는 사이 커밋\n"))
    assert trip.go() == 1
    assert origin_head(world) == before


@pytest.mark.parametrize("failed, code", [((OLD_TEST,), 0), ((OLD_TEST, NEW_TEST), 1)], ids=["물려받은 것뿐", "새 실패"])
def test_바탕은_맞춘_deploy_커밋이다(
    world: dict[str, Path], capsys: pytest.CaptureFixture[str], failed: tuple[str, ...], code: int,
) -> None:
    before = origin_head(world)
    sha = commit(world["me"], "models.py", "mine\n")
    trip = Trip(world)
    trip.hub.results[CI], trip.hub.base[CI] = broke(*failed), [(before, "completed", broke(OLD_TEST))]
    assert trip.go() == code
    assert origin_head(world) == (before if code else sha)
    if not code:
        assert "ci_watch.py" in capsys.readouterr().out  # 초록이 아닌 채 올렸으니 CI 를 계속 본다


def test_PC_몫이_깨지면_올리지_않고_임시_브랜치도_지운다(world: dict[str, Path]) -> None:
    before = origin_head(world)
    commit(world["me"], "models.py", "mine\n")
    trip = Trip(world, fails_at="tests(PC 몫)")
    assert trip.go() == 1
    assert trip.steps == SMOOTH[:-1] and len(trip.hub.cancelled) == 3
    assert origin_head(world) == before and trip.left_on_origin() == ""


def test_PC_몫이_없으면_차례도_시험도_없이_GitHub_만_기다린다(world: dict[str, Path], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(dp, "_selection", lambda root: {**WIDE, "pc_share": []})
    commit(world["me"], "models.py", "mine\n")
    trip = Trip(world)
    assert trip.go() == 0
    assert trip.steps == ["rules", "올림", "기다림"]


# --- PC 길로 가는 때 ------------------------------------------------------------------------------
def test_GitHub_를_쓸_수_없으면_PC_에서_전부_돌리고_올린다(world: dict[str, Path], capsys: pytest.CaptureFixture[str]) -> None:
    sha = commit(world["me"], "models.py", "mine\n")
    trip = Trip(world)
    trip.hub.ready_answer = (False, "gh 로그인이 풀렸습니다")
    assert trip.go() == 0
    assert trip.steps == ["rules", "차례", "tests", "넘김"]
    assert origin_head(world) == sha and "ci_watch.py" in capsys.readouterr().out


def test_기다리다_포기하면_PC_몫이_아니라_전부_돌린다(world: dict[str, Path]) -> None:
    commit(world["me"], "models.py", "mine\n")
    trip = Trip(world)
    trip.hub.never = {CI}
    assert trip.go() == 0
    assert trip.steps == [*SMOOTH, "차례", "tests", "넘김"]
    assert trip.left_on_origin() == ""


@pytest.mark.parametrize("found", [None, {"after_rules": 40, "github_first": "", "pc_share": []}], ids=["못 고름", "넓지 않음"])
def test_모든_화면에_닿지_않는_푸시는_지금처럼_PC_에서_돈다(
    world: dict[str, Path], monkeypatch: pytest.MonkeyPatch, found: Any,
) -> None:
    monkeypatch.setattr(dp, "_selection", lambda root: found)
    commit(world["me"], "m.txt", "mine\n")
    trip = Trip(world)
    assert trip.go() == 0
    assert trip.steps == ["rules", "차례", "tests", "넘김"] and trip.hub.writes == []


def test_스위치를_끄면_PC_에서_돈다(world: dict[str, Path], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(first.SWITCH_ENV, "off")
    commit(world["me"], "models.py", "mine\n")
    trip = Trip(world)
    assert trip.go() == 0
    assert trip.steps == ["rules", "차례", "tests", "넘김"] and trip.hub.writes == []


# --- 그 밖 ---------------------------------------------------------------------------------------
@pytest.mark.parametrize("ready, word", [((True, ""), "임시 브랜치도 만들지 않습니다"), ((False, "로그인 풀림"), "PC 에서 전부")])
def test_dry_run_은_어느_길로_갈지만_알린다(
    world: dict[str, Path], capsys: pytest.CaptureFixture[str], ready: tuple[bool, str], word: str,
) -> None:
    before = origin_head(world)
    commit(world["me"], "models.py", "mine\n")
    trip = Trip(world)
    trip.hub.ready_answer = ready
    assert trip.go(dry_run=True) == 0
    assert trip.steps == ["rules"] and trip.hub.writes == [] and origin_head(world) == before
    said = trip.hub.text + capsys.readouterr().out
    assert word in said and "models.py" in said and "1개" in said


def test_남의_커밋이_섞였으면_임시_브랜치도_올리지_않는다(world: dict[str, Path]) -> None:
    commit(world["me"], "models.py", "mine\n")
    trip = Trip(world)
    assert trip.go(classify=foreign) == dp.EXIT_FOREIGN
    assert trip.steps == [] and trip.hub.writes == []


def test_갈래_검사는_그_시험_하나만_돌린다(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: dict[str, Any] = {}

    def fake(cmd: list[str], **kw: Any) -> Any:
        seen.update(cmd=cmd, env=kw["env"])
        return types.SimpleNamespace(returncode=4)

    monkeypatch.setattr(dp.subprocess, "run", fake)
    assert dp.run_smoke("somewhere", "heads") == 4
    (test,) = [part for part in seen["cmd"] if part.endswith(".py")]
    assert (Path(__file__).resolve().parents[2] / test).is_file()
    assert seen["env"]["DATABASE_URL"].startswith("sqlite") and seen["env"]["FOMS_PYTEST_NO_LOCK"] == "1"


def test_진짜_바깥은_저장소_폴더에서_ci_watch_의_gh_를_부른다(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """gh 는 지금 있는 폴더로 저장소를 정한다. 저장소 밖에서 `--project-root` 로 부른 푸시가 아무 답도 못 읽던 일(2026-12-24)."""
    import ci_watch

    seen: dict[str, Any] = {}

    def fake(cmd: list[str], **kw: Any) -> Any:
        seen.update(cmd=cmd, cwd=kw.get("cwd"))
        return types.SimpleNamespace(returncode=0, stdout="[]", stderr="")

    monkeypatch.setattr(ci_watch.subprocess, "run", fake)
    out = first.real_outside(dp._git, str(tmp_path))
    assert out.git is dp._git and out.ready is ci_watch.gh_ready and out.gh(["run", "list"]) == (0, "[]", "")
    assert seen == {"cmd": ["gh", "run", "list"], "cwd": str(tmp_path)}


def test_푸시_도구는_진짜_바깥에_저장소_폴더를_넘긴다(world: dict[str, Path], monkeypatch: pytest.MonkeyPatch) -> None:
    commit(world["me"], "models.py", "mine\n")
    trip, asked = Trip(world), []
    monkeypatch.setattr(first, "real_outside", lambda _, root: asked.append(root) or trip.hub.outside())
    assert run(world, skip_smoke=False, smoke=trip.smoke, turn=trip.turn, session_id=SID) == 0
    assert asked == [str(world["me"])] and trip.steps[: len(SMOOTH)] == SMOOTH


def test_PC_몫_스위치는_끝나면_꺼진다() -> None:
    with pytest.raises(subprocess.SubprocessError), first.pc_share_only():
        assert os.environ[first.PC_SHARE_ENV] == "1"
        raise subprocess.SubprocessError
    assert first.PC_SHARE_ENV not in os.environ
