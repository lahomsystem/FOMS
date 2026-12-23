"""GitHub 검사 결과를 읽는다 — 세 검사가 다 끝났는지, 어떤 시험이 깨졌는지, 앞 커밋부터 깨져 있던 것인지.

설계서: docs/specs/2026-12-23-pc-github-tests_SPEC.md §2.2. 쓰는 곳은 github_first.py 이다.

여기서는 읽기만 한다. gh 는 늘 바깥에서 받아(`Gh`) 부른다. 읽지 못했거나 알 수 없으면 "통과"나 "물려받은 것"으로 치지 않는다.
`ci_watch.py` 의 `watch_once` · `watch_quick` 은 검사가 하나도 없을 때 통과로 치므로 쓰지 않는다.
"""
from __future__ import annotations

import json
import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from typing import Any

Gh = Callable[[list[str]], "tuple[int, str, str]"]
Run = dict[str, Any]

#: 셋이 모두 있고 모두 success 여야 통과다. 값은 그 검사에서 본 시험을 돌리는 단계의 이름이다.
TEST_STEPS = {
    "FOMS CI": "Run tests",
    "Harness CI": "Run harness tests",
    "FOMS PostgreSQL Lane": "Run PostgreSQL lane",
}
CHECKS = tuple(TEST_STEPS)
#: 앱이 켜지는지 보는 단계와 끊어진 이름을 찾는 단계.
APP_STEP, REFS_STEP = "App import (APP_OK)", "끊어진 이름 검사"
#: 본 시험 말고 꼭 돌아야 하는 단계. 본 시험이 깨져도 돌게 워크플로에 적어 두었다(`!cancelled()`).
#: 돌지 않았으면 거기서 새로 깨진 것을 모르니 "전부터 깨져 있던 것뿐"이라고 할 수 없다.
OTHER_STEPS = {
    "FOMS CI": ("Run Redis lane (RQ positive path / rq API drift)", "Run UI structural tests (no Playwright PNG regression)"),
    "Harness CI": (APP_STEP, REFS_STEP),
    "FOMS PostgreSQL Lane": (),
}
DEPLOY = "deploy"
RUN_FIELDS = "databaseId,event,headSha,status,conclusion,workflowName"
#: 바탕 커밋에서 거슬러 올라가며 살펴볼 deploy 검사의 수.
BASE_RUNS = 60
_CONCLUSION_KO = {"cancelled": "취소됨", "timed_out": "시간 초과", "skipped": "건너뜀", "startup_failure": "시작 실패"}
_ANSI = re.compile(r"\x1b\[[0-9;]*m")
#: `--log-failed` 한 줄: job 이름 ⇥ 단계 ⇥ 시각 글.
_LOG_LINE = re.compile(r"^(?P<job>[^\t]*)\t(?P<step>[^\t]*)\t\S+ (?P<text>.*)$")
#: 깨진 시험 이름은 pytest 가 끝에 줄 맨 앞부터 적는다. 대괄호 안에도 " - " 가 있을 수 있어 닫는 괄호까지 읽는다.
_TEST = re.compile(r"^(?:FAILED|ERROR) (tests/\S+?\.py(?:::(?:[^\[\s]*\[.*?\](?= - |$)|.*?))?)(?: - .*)?$")
#: 끊어진 곳은 broken_refs.py 가 네 칸 들여 적는다. 줄 번호는 위쪽 글이 늘면 밀리므로 이름에서 뺀다.
_REF = re.compile(r"^ {4}(\S.* — .*)$")
_LINE_NO = re.compile(r"(?<=\S):\d+(?= )")


@dataclass
class Broken:
    """검사 하나에서 깨진 것. unsure 가 있으면 돌지 못한 시험이 있을 수 있어 바탕과 견줄 수 없다."""

    names: set[str] = field(default_factory=set)
    unsure: str = ""


@dataclass
class Base:
    """바탕 커밋에서 깨져 있던 것. state 는 "ok" · "running"(아직 도는 중) · "unknown"(알 수 없음)."""

    state: str
    names: set[str] = field(default_factory=set)


def _read(gh: Gh, *args: str) -> Any:
    """gh 가 준 JSON. 못 읽으면 None."""
    rc, out, _ = gh(list(args))
    if rc != 0 or not out.strip():
        return None
    try:
        return json.loads(out)
    except ValueError:
        return None


def runs_of(gh: Gh, branch: str, sha: str) -> list[Run] | None:
    """그 브랜치의 그 커밋에서 돈 검사 전부. 조회하지 못하면 None 이고, 빈 목록은 정말 없다는 뜻이다."""
    found = _read(gh, "run", "list", "--branch", branch, "--commit", sha, "--limit", "20", "--json", RUN_FIELDS)
    return found if isinstance(found, list) else None


def checks_of(gh: Gh, branch: str, sha: str) -> dict[str, Run] | None:
    """세 검사 가운데 지금 목록에 나타난 것(이름 → 검사). 조회하지 못하면 None."""
    runs = runs_of(gh, branch, sha)
    if runs is None:
        return None
    found: dict[str, Run] = {}
    for run in runs:  # 새것부터 온다
        if run.get("workflowName") in CHECKS:
            found.setdefault(run["workflowName"], run)
    return found


def finished(checks: dict[str, Run]) -> bool:
    """세 검사가 모두 있고 모두 끝났나."""
    return all(checks.get(name, {}).get("status") == "completed" for name in CHECKS)


def not_green(checks: dict[str, Run]) -> list[Run]:
    """통과하지 못한 검사. 취소 · 시간 초과 · 건너뜀도 통과가 아니다."""
    return [run for run in checks.values() if run.get("conclusion") != "success"]


def state_ko(run: Run | None) -> str:
    """검사 하나의 상태를 화면에 적을 말로."""
    if run is None:
        return "시작 전"
    if run.get("status") != "completed":
        return "도는 중"
    conclusion = run.get("conclusion") or ""
    return "통과" if conclusion == "success" else _CONCLUSION_KO.get(conclusion, "깨짐")


def broken_names(log: str) -> dict[tuple[str, str], set[str]]:
    """`gh run view --log-failed` 의 글에서 (job 이름, 단계) → 깨진 시험과 끊어진 곳의 이름."""
    found: dict[tuple[str, str], set[str]] = {}
    for line in log.splitlines():
        hit = _LOG_LINE.match(_ANSI.sub("", line).lstrip("\ufeff").rstrip())
        if hit is None:
            continue
        test = _TEST.match(hit["text"])
        ref = _REF.match(hit["text"]) if hit["step"] == REFS_STEP else None
        name = test[1] if test else _LINE_NO.sub("", ref[1], count=1) if ref else ""
        if name:
            found.setdefault((hit["job"], hit["step"]), set()).add(name)
    return found


def jobs_of(gh: Gh, run: Run) -> list[dict[str, Any]] | None:
    """검사 하나의 job 과 단계들. 못 읽으면 None."""
    found = _read(gh, "run", "view", str(run["databaseId"]), "--json", "jobs")
    jobs = found.get("jobs") if isinstance(found, dict) else None
    return jobs if isinstance(jobs, list) and jobs else None


def ran_tests(jobs: Iterable[dict[str, Any]], workflow: str) -> bool:
    """시험을 실제로 돌았나. 문서만 고친 푸시는 시험 단계를 통째로 건너뛰고도 초록이다."""
    steps = [s for job in jobs for s in job.get("steps") or [] if s.get("name") == TEST_STEPS[workflow]]
    return bool(steps) and all(s.get("conclusion") != "skipped" for s in steps)


def _ends(job: dict[str, Any]) -> dict[str, str]:
    """job 하나의 단계 이름 → 결론."""
    return {str(step.get("name")): str(step.get("conclusion") or "") for step in job.get("steps") or []}


def _add_job(result: Broken, workflow: str, job: dict[str, Any], named: dict[tuple[str, str], set[str]]) -> None:
    """깨진 job 하나를 단계마다 따로 적는다. 한 단계에서 이름을 찾았다고 넘어가면 다른 단계에서 깨진 것이 묻힌다."""
    where = str(job.get("name"))
    label, ends = f"{workflow} / {where}", _ends(job)
    bad = [step for step, end in ends.items() if end not in ("success", "skipped", "")]
    if not bad:
        result.names.add(label)
    for step in bad:
        # 깨진 단계가 하나뿐이면 gh 가 단계 이름을 못 적은 줄("UNKNOWN STEP")도 그 단계의 것이다
        names = set().union(*(found for (job_name, at), found in named.items() if job_name == where and (at == step or len(bad) == 1)))
        result.names |= names or {f"{label} / {step}"}
        if not names and step != APP_STEP and step in (TEST_STEPS[workflow], *OTHER_STEPS[workflow]):
            result.unsure = f"{label} / {step} 에서 무엇이 깨졌는지 이름을 찾지 못했습니다"
        elif any(name.endswith(".py") for name in names):  # 파일을 읽다가 깨지면 pytest 는 시험을 하나도 돌리지 않는다
            result.unsure = f"{label} 이 시험 파일을 읽다가 멈춰 나머지 시험이 돌지 않았습니다"
    if job.get("conclusion") != "failure":
        result.unsure = f"{label} 이 끝까지 돌지 못했습니다"
    elif ends.get(TEST_STEPS[workflow]) == "skipped":
        result.unsure = f"{label} 이 시험을 돌리기 전에 멈췄습니다"


def broken(gh: Gh, run: Run, jobs: list[dict[str, Any]] | None) -> Broken:
    """검사 하나에서 깨진 것의 이름. 이름을 적지 않는 단계가 깨졌으면 "검사 / job / 단계" 를 이름으로 쓴다."""
    workflow = str(run["workflowName"])
    if run.get("conclusion") != "failure":
        return Broken({f"{workflow} ({state_ko(run)})"}, f"{workflow} 검사가 끝까지 돌지 못했습니다({state_ko(run)})")
    if jobs is None:
        return Broken({workflow}, f"{workflow} 검사의 자세한 결과를 읽지 못했습니다")
    rc, log, _ = gh(["run", "view", str(run["databaseId"]), "--log-failed"])
    named = broken_names(log) if rc == 0 else {}
    result = Broken()
    for job in jobs:
        if job.get("conclusion") not in ("success", "skipped"):
            _add_job(result, workflow, job, named)
    for step in (TEST_STEPS[workflow], *OTHER_STEPS[workflow]):
        if not any(_ends(job).get(step) in ("success", "failure") for job in jobs):
            result.unsure = result.unsure or f"{workflow} 의 '{step}' 단계가 돌지 않았습니다"
    if not result.names:
        return Broken({workflow}, f"{workflow} 검사에서 무엇이 깨졌는지 찾지 못했습니다")
    return result


def broken_at_base(gh: Gh, workflow: str, commits: list[str]) -> Base:
    """바탕 커밋(commits 의 첫 번째, 나머지는 그 앞 커밋들)의 deploy 검사에서 이미 깨져 있던 것.

    바탕이 문서만 고친 푸시라 시험을 건너뛰었으면, 시험을 실제로 돌린 앞 커밋까지 거슬러 올라간다.
    """
    runs = _read(gh, "run", "list", "--branch", DEPLOY, "--workflow", workflow, "--limit", str(BASE_RUNS), "--json", RUN_FIELDS)
    if not isinstance(runs, list):
        return Base("unknown")
    by_sha: dict[str, Run] = {}
    for run in runs:
        if run.get("event") == "push":
            by_sha.setdefault(str(run.get("headSha")), run)
    if not commits or commits[0] not in by_sha:  # 방금 올라간 커밋이면 아직 목록에 없을 수 있다. 앞 커밋으로 대신 견주지 않는다
        return Base("running")
    names: set[str] = set()
    for sha in commits:
        found = by_sha.get(sha)
        if found is None:  # 여러 커밋을 한 번에 올리면 마지막 커밋에만 검사가 붙는다
            continue
        if found.get("status") != "completed":
            return Base("running")
        jobs = jobs_of(gh, found)
        if jobs is None or found.get("conclusion") not in ("success", "failure"):
            return Base("unknown")
        if found["conclusion"] == "failure":
            names |= broken(gh, found, jobs).names
        if ran_tests(jobs, workflow):
            return Base("ok", names)
    return Base("unknown")
