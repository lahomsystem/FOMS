"""모든 화면에 닿는 파일을 고친 푸시를 임시 브랜치에 먼저 올려 GitHub 검사를 통과시킨다.

설계서: docs/specs/2026-12-23-pc-github-tests_SPEC.md §2.2. 부르는 곳은 deploy_push.py 이다.

`run()` 이 돌려주는 것:
  0    : 통과. 깨진 것이 있어도 모두 앞 커밋부터 깨져 있던 것이면 통과다. deploy 에 올리는 일은 부른 쪽이 한다.
  1 등 : 깨졌거나, 새로 깨진 것인지 가릴 수 없다. 올리지 않는다.
  None : GitHub 를 쓸 수 없다(로그인 · 연결 · 시간). 부른 쪽이 PC 에서 전부 돌린다.
`check_then_push()` 는 그 앞뒤를 잇는다. 통과하면 deploy 를 다시 받아 맞추고, 커밋이 바뀌었으면 가벼운 검사를 다시 한 뒤 올린다.

순서: 임시 브랜치 올리기 → 그동안 GitHub 가 못 하는 시험만 PC 에서 돌리기 → GitHub 검사 셋이 끝나기를 기다리기 → 판정.
끝나면 통과하든 깨지든 중간에 끊든 임시 브랜치를 지우고, 아직 돌고 있는 검사를 취소한다. 자기가 만든 것만 건드린다.
하루 넘게 남은 임시 브랜치는 누가 만들었든 다음 푸시가 시작할 때 치운다.
"""
from __future__ import annotations

import os
import re
import subprocess
import time
from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, contextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta
from functools import partial
from typing import Any

import github_checks as checks_tool
from github_checks import CHECKS, Gh, Run

REMOTE = "origin"
#: "off" 면 이 길을 쓰지 않고 늘 PC 에서 돌린다.
SWITCH_ENV = "FOMS_GITHUB_FIRST"
#: 켜 두면 시험 고르기 도구가 GitHub 가 못 하는 시험만 고른다(smoke_select.py 의 PC_SHARE_ENV 와 같은 글자).
PC_SHARE_ENV = "FOMS_SMOKE_PC_SHARE"
PREFIX = "deploy-check/"
#: 임시 브랜치를 올린 때부터 센다. 이 안에 세 검사가 목록에 나타나지 않으면 PC 에서 돌린다.
START_LIMIT_S = 120.0
TOTAL_LIMIT_S = 900.0
POLL_S = 12.0
STALE_AFTER = timedelta(days=1)
#: 조회가 잇달아 이만큼 실패할 때마다 로그인이 풀린 것인지 본다.
LOOKS_BEFORE_LOGIN_CHECK = 3
#: 한 번도 조회하지 못한 채 이만큼 물었으면(2분) PC 에서 돌린다.
LOOKS_NEVER_SEEN = 10
CANCEL_LOOKS = 3
SHOWN_NAMES = 50
_NAME = re.compile(rf"^{PREFIX}(\d\d)(\d\d)-(\d\d)(\d\d)-[0-9a-f]{{8}}-[0-9A-Za-z]+(?:-\d+)?$")


class UsePc(Exception):
    """GitHub 를 쓸 수 없어 PC 에서 전부 돌린다. 글은 그 까닭이다."""


def _say(message: str) -> None:
    print(message, flush=True)


@dataclass
class Outside:
    """바깥에 하는 일. 시험은 여기에 가짜를 넣는다."""

    git: Callable[..., "subprocess.CompletedProcess[str]"]  # git(저장소, *인자)
    gh: Gh
    ready: Callable[[], "tuple[bool, str]"]
    clock: Callable[[], float] = time.monotonic
    sleep: Callable[[float], None] = time.sleep
    now: Callable[[], datetime] = datetime.now
    say: Callable[[str], None] = _say


def real_outside(git: Callable[..., "subprocess.CompletedProcess[str]"], root: str) -> Outside:
    import ci_watch

    # gh 는 지금 있는 폴더를 보고 어느 저장소인지 정한다. 저장소 밖에서 부른 푸시도 되게 폴더를 넘긴다
    return Outside(git=git, gh=partial(ci_watch.run_gh, cwd=root), ready=ci_watch.gh_ready)


@contextmanager
def pc_share_only() -> Iterator[None]:
    """이 안에서 도는 smoke 는 GitHub 가 못 하는 시험만 돌린다."""
    os.environ[PC_SHARE_ENV] = "1"
    try:
        yield
    finally:
        os.environ.pop(PC_SHARE_ENV, None)


@dataclass
class Trial:
    """이번 시도 하나."""

    root: str
    sha: str
    base: str  # 맞춘 origin/deploy
    branch: str
    out: Outside
    sent_at: float | None = None  # 임시 브랜치를 올린 때. 못 올렸으면 None

    def waited(self) -> float:
        return self.out.clock() - (self.sent_at or 0.0)


def branch_name(sha: str, session_id: str | None, now: datetime) -> str:
    who = re.sub(r"[^0-9A-Za-z]", "", session_id or "")[:8] or "nosession"
    return f"{PREFIX}{now:%m%d-%H%M}-{sha[:8]}-{who}"


def is_stale(name: str, now: datetime) -> bool:
    """하루 넘게 남은 임시 브랜치인가. 이름을 읽을 수 없으면 아니라고 본다."""
    hit = _NAME.match(name)
    if not hit:
        return False
    month, day, hour, minute = map(int, hit.groups())
    for year in (now.year + 1, now.year, now.year - 1):  # 이름에 해가 없어 지금과 가장 가까운 지난 때로 읽는다
        try:
            made = datetime(year, month, day, hour, minute)
        except ValueError:
            continue
        if made <= now + STALE_AFTER:  # 시계가 조금 빠른 PC 가 방금 만든 것을 한 해 전 것으로 읽지 않게
            return now - made > STALE_AFTER
    return False


def sweep_old(root: str, out: Outside) -> None:
    """하루 넘게 남은 임시 브랜치를 치운다. 못 치워도 이번 푸시는 그대로 간다."""
    listed = out.git(root, "ls-remote", "--heads", REMOTE, f"refs/heads/{PREFIX}*")
    if listed.returncode != 0:
        return
    names = [line.split("\t", 1)[1].removeprefix("refs/heads/") for line in listed.stdout.splitlines() if "\t" in line]
    for name in names:
        if is_stale(name, out.now()) and out.git(root, "push", REMOTE, "--delete", f"refs/heads/{name}").returncode == 0:
            out.say(f"하루 넘게 남아 있던 임시 브랜치를 지웠습니다: {name}")


def _fresh_name(sha: str, session_id: str | None, out: Outside) -> str:
    """아직 한 번도 쓰지 않은 이름. 같은 이름을 다시 쓰면 GitHub 가 앞 시도와 달라진 파일만 보고 시험을 건너뛸 수 있다."""
    first = branch_name(sha, session_id, out.now())
    name, count = first, 1
    while checks_tool.runs_of(out.gh, name, sha):  # 같은 분에 같은 커밋으로 다시 부른 때다
        count += 1
        name = f"{first}-{count}"
    return name


def _cancel_unfinished(trial: Trial) -> None:
    """아직 돌고 있는 이번 시도의 검사를 취소한다. 막 올린 뒤라면 목록에 나타날 때까지 잠깐 기다린다."""
    asked: set[str] = set()
    looks = 1 if trial.sent_at is None else CANCEL_LOOKS
    for look in range(looks):
        runs = checks_tool.runs_of(trial.out.gh, trial.branch, trial.sha)
        for run in runs or []:
            number = str(run["databaseId"])
            if run.get("status") != "completed" and number not in asked:
                asked.add(number)
                trial.out.gh(["run", "cancel", number])
        if {run.get("workflowName") for run in runs or []} >= set(CHECKS):
            return
        if look + 1 < looks:
            trial.out.sleep(5.0)


def _last_line(text: str | None) -> str:
    """바깥 명령이 남긴 마지막 말. 괄호까지 붙인다."""
    lines = (text or "").strip().splitlines()
    return f"({lines[-1]})" if lines else ""


def _wait(trial: Trial) -> dict[str, Run]:
    """세 검사가 모두 끝나기를 기다린다. 한도보다 상태를 먼저 본다 — 이미 끝났으면 시간이 지났어도 그 결과를 쓴다."""
    out, shown, blind = trial.out, "", 0
    while True:
        found = checks_tool.checks_of(out.gh, trial.branch, trial.sha)
        if found is None:
            blind += 1
            if blind % LOOKS_BEFORE_LOGIN_CHECK == 0:
                ready, why = out.ready()
                if not ready:
                    raise UsePc(why)
            if not shown and blind >= LOOKS_NEVER_SEEN:
                _, _, said = out.gh(["run", "list", "--limit", "1"])
                raise UsePc("GitHub 검사를 한 번도 조회하지 못했습니다" + _last_line(said))
        else:
            blind = 0
            line = " · ".join(f"{name} {checks_tool.state_ko(found.get(name))}" for name in CHECKS)
            if line != shown:
                out.say(f"  GitHub 검사({trial.waited():.0f}초): {line}")
                shown = line
            if checks_tool.finished(found):
                return found
            if trial.waited() >= START_LIMIT_S and len(found) < len(CHECKS):
                raise UsePc(f"올린 지 {START_LIMIT_S / 60:.0f}분이 지나도 GitHub 검사 셋이 다 시작되지 않았습니다")
        if trial.waited() >= TOTAL_LIMIT_S:
            raise UsePc(f"{TOTAL_LIMIT_S / 60:.0f}분이 지나도 GitHub 검사가 끝나지 않았습니다")
        out.sleep(POLL_S)


def _base_result(trial: Trial, workflow: str, commits: list[str]) -> checks_tool.Base:
    """바탕 커밋의 결과. 아직 돌고 있으면 전체 한도 안에서 기다린다."""
    told = False
    while True:
        base = checks_tool.broken_at_base(trial.out.gh, workflow, commits)
        if base.state != "running" or trial.waited() >= TOTAL_LIMIT_S:
            return base
        if not told:
            trial.out.say(f"  깨진 시험이 전부터 깨져 있었는지 보려고 바탕 커밋 {trial.base[:8]} 의 {workflow} 검사를 기다립니다.")
            told = True
        trial.out.sleep(POLL_S)


def _tell_names(out: Outside, title: str, names: set[str]) -> None:
    ordered = sorted(names)
    rest = f"\n  … 외 {len(ordered) - SHOWN_NAMES}개" if len(ordered) > SHOWN_NAMES else ""
    out.say(f"{title} {len(ordered)}개:\n" + "\n".join(f"  - {name}" for name in ordered[:SHOWN_NAMES]) + rest)


def _judge(trial: Trial, found: dict[str, Run]) -> int:
    """깨진 검사를 바탕 커밋과 견준다. 0 = 새로 깨뜨린 것이 없다, 1 = 새로 깨졌거나 가릴 수 없다."""
    out = trial.out
    bad = checks_tool.not_green(found)
    results = {str(run["workflowName"]): checks_tool.broken(out.gh, run, checks_tool.jobs_of(out.gh, run)) for run in bad}
    every = set().union(*(result.names for result in results.values()))
    logs = "자세한 글: " + " / ".join(f"gh run view {run['databaseId']} --log-failed" for run in bad)
    unsure = [result.unsure for result in results.values() if result.unsure]
    if unsure:
        _tell_names(out, "GitHub 검사에서 깨진 것", every)
        out.say("새로 깨진 것인지 가릴 수 없어 올리지 않습니다 — " + " / ".join(unsure) + f".\n{logs}")
        return 1
    listed = out.git(trial.root, "rev-list", "--first-parent", "-n", "100", trial.base)
    commits = listed.stdout.split() if listed.returncode == 0 else []
    fresh: set[str] = set()
    for workflow, result in results.items():
        base = _base_result(trial, workflow, commits)
        if base.state != "ok":
            _tell_names(out, "GitHub 검사에서 깨진 것", every)
            why = "아직 끝나지 않아" if base.state == "running" else "결과를 알 수 없어"
            out.say(f"바탕 커밋 {trial.base[:8]} 의 {workflow} 검사가 {why} 새로 깨진 것인지 가릴 수 없습니다. 올리지 않습니다.\n{logs}")
            return 1
        fresh |= result.names - base.names
    if fresh:
        _tell_names(out, "이번에 새로 깨진 것", fresh)
        if every - fresh:
            _tell_names(out, "앞 커밋부터 깨져 있던 것", every - fresh)
        out.say(f"올리지 않습니다. 고친 뒤 다시 부르세요.\n{logs}")
        return 1
    _tell_names(out, "앞 커밋부터 깨져 있던 것", every)
    out.say("이번에 새로 깨뜨린 것은 없어 그대로 올립니다.")
    return 0


def _try(trial: Trial, pc_tests: Callable[[], int] | None, on_green: Callable[[str], None]) -> int:
    out = trial.out
    sent = out.git(trial.root, "push", REMOTE, f"{trial.sha}:refs/heads/{trial.branch}")
    if sent.returncode != 0:
        raise UsePc("임시 브랜치를 올리지 못했습니다" + _last_line(sent.stderr))
    trial.sent_at = out.clock()
    out.say(f"임시 브랜치 {trial.branch} 에 올렸습니다. GitHub 검사 셋이 돕니다.")
    if pc_tests:
        code = pc_tests()
        if code != 0:
            out.say("GitHub 가 못 하는 시험이 PC 에서 깨져 올리지 않습니다. GitHub 검사도 멈춥니다.")
            return code
    found = _wait(trial)
    if checks_tool.not_green(found):
        return _judge(trial, found)
    out.say(f"GitHub 검사 셋을 모두 통과했습니다({trial.waited():.0f}초).")
    on_green(trial.sha)
    return 0


def run(
    root: str, sha: str, base: str, session_id: str | None, out: Outside, *,
    pc_tests: Callable[[], int] | None, on_green: Callable[[str], None],
) -> int | None:
    """커밋 sha 를 GitHub 에서 먼저 확인한다. pc_tests 는 GitHub 가 못 하는 시험을 도는 일(없으면 None)이고 차례는 그 안에서만 쥔다."""
    ready, why = out.ready()
    if not ready:
        out.say(f"GitHub 를 쓸 수 없어 PC 에서 전부 돌립니다 — {why}.")
        return None
    sweep_old(root, out)
    trial = Trial(root, sha, base, _fresh_name(sha, session_id, out), out)
    settled = False
    try:
        code = _try(trial, pc_tests, on_green)
        settled = code == 0
        return code
    except UsePc as exc:
        out.say(f"GitHub 를 쓸 수 없어 PC 에서 전부 돌립니다 — {exc}.")
        return None
    finally:
        # 다시 끊어도 브랜치는 남지 않게 지우는 일부터 한다. 올리다 답만 끊겼을 수 있어 실패했을 때도 지워 본다
        gone = out.git(root, "push", REMOTE, "--delete", f"refs/heads/{trial.branch}")
        if gone.returncode != 0 and trial.sent_at is not None:
            out.say(f"임시 브랜치 {trial.branch} 를 지우지 못했습니다. 하루가 지나면 다음 푸시가 치웁니다.")
        if not settled:
            _cancel_unfinished(trial)


@dataclass
class Caller:
    """deploy_push.py 가 맡기는 일. 0 이 아닌 답은 그대로 끝 코드가 된다."""

    root: str
    session_id: str | None
    checked: str  # 규칙 검사를 마친 커밋
    dry_run: bool
    turn: Callable[[], "AbstractContextManager[Any]"]  # 큰 시험 차례
    stage: Callable[[str], int]  # 시험 한 단계: "rules" · "tests" · "heads"
    sync: Callable[[], int]  # deploy 를 다시 받아 맞추기
    push: Callable[[], int]


def check_then_push(call: Caller, found: dict[str, Any], out: Outside, on_green: Callable[[str], None]) -> int | None:
    """GitHub 에서 먼저 통과시키고 deploy 에 올린다. found 는 시험 고르기 결과다. GitHub 를 쓸 수 없으면 None."""
    share = found["pc_share"]
    out.say(f"모든 화면에 닿는 파일을 고쳤습니다: {found['github_first']}. GitHub 에서 먼저 통과시킵니다"
            f"(PC 는 GitHub 가 못 하는 시험 파일 {len(share)}개만 돌립니다).")
    if call.dry_run:
        ready, why = out.ready()
        out.say("--dry-run 이라 시험을 돌리지 않고 임시 브랜치도 만들지 않습니다." if ready
                else f"다만 지금은 GitHub 를 쓸 수 없어 실제로 올릴 때는 PC 에서 전부 돌리게 됩니다 — {why}.")
        return 0

    def head() -> str:
        return (out.git(call.root, "rev-parse", "HEAD").stdout or "").strip()

    def pc_tests() -> int:
        with pc_share_only(), call.turn():
            return call.stage("tests")

    sent = head()
    # 다른 창이 그 사이 deploy 를 받아 왔을 수 있어, 이 커밋이 실제로 딛고 선 자리를 바탕으로 삼는다
    base = (out.git(call.root, "merge-base", "HEAD", f"{REMOTE}/{checks_tool.DEPLOY}").stdout or "").strip()
    code = run(call.root, sent, base, call.session_id, out, pc_tests=pc_tests if share else None, on_green=on_green)
    if code != 0:
        return code
    if head() != sent:
        out.say("GitHub 에서 확인하는 사이 커밋이 더 생겨 올리지 않습니다. 새 커밋은 아직 시험하지 않았으니 다시 부르세요.")
        return 1
    code = call.sync()
    if code == 0 and head() != call.checked:
        out.say("그 사이 올릴 커밋이 바뀌어 규칙 검사와 마이그레이션 갈래 검사를 다시 합니다.")
        code = call.stage("rules") or call.stage("heads")
    return call.push() if code == 0 else code
