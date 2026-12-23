"""GitHub 검사 결과 읽기 — 워크플로 파일과 이름이 맞는지, 깨진 시험 이름을 실제 출력에서 옮겨 오는지, 바탕 커밋을 바로 찾는지."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest
from github_first_support import BASE, CI, HARNESS_CI, NEW_TEST, OLD_TEST, OLDER, PG, FakeGitHub, Result, broke, checks, docs_only, first, job, log_line

ROOT = Path(__file__).resolve().parents[2]
FILES = {CI: "ci.yml", HARNESS_CI: "harness-ci.yml", PG: "postgres-lane.yml"}
#: 문서만 고친 푸시에서만 도는 단계. 그때 본 시험은 건너뛴다.
DOCS_STEP = "Run docs-facing contracts (docs-only change)"
REDIS, UI = checks.OTHER_STEPS[CI]


def _workflow(workflow: str) -> tuple[str, list[list[dict[str, str]]]]:
    """검사 파일의 머리글과 job 마다의 단계. GitHub 의 하네스 검사에는 yaml 이 깔려 있지 않아 글로 읽는다."""
    text = (ROOT / ".github/workflows" / FILES[workflow]).read_text(encoding="utf-8")
    head, _, body = re.sub(r"(?m)^ *#.*\n", "", text).partition("\njobs:\n")
    jobs = []
    for one in re.split(r"(?m)^  [\w-]+:\n", body)[1:]:
        steps = re.split(r"(?m)^ +- (?=(?:name|uses|id|run):)", one.partition("    steps:\n")[2])[1:]
        # 같은 칸이 또 나오면(run 안의 글) 앞의 것이 맞다
        fields = [dict(reversed(re.findall(r"(?m)^ *(name|id|if): *(.+)$", step))) for step in steps]
        jobs.append([{**found, "run": step.partition("run:")[2]} for found, step in zip(fields, steps, strict=True)])
    assert jobs and all(jobs), workflow
    return head, jobs


@pytest.mark.parametrize("workflow", checks.CHECKS)
def test_검사_이름과_시험_단계와_임시_브랜치가_워크플로_파일과_같다(workflow: str) -> None:
    head, jobs = _workflow(workflow)
    steps = {step.get("name"): step["run"] for steps in jobs for step in steps}
    watched = {checks.TEST_STEPS[workflow], *checks.OTHER_STEPS[workflow]}
    assert head.startswith(f"name: {workflow}\n")
    assert watched <= set(steps)
    assert {name for name, run in steps.items() if "pytest" in run} - {DOCS_STEP} <= watched  # 새 시험 단계도 지켜본다
    push = head.partition("  push:\n")[2].partition("  pull_request:\n")[0]
    assert re.search(rf'^    branches: \[.*"{re.escape(first.PREFIX)}\*\*".*\]$', push, re.M)


@pytest.mark.parametrize("workflow", checks.CHECKS)
def test_본_시험_뒤의_단계는_본_시험이_깨져도_돈다(workflow: str) -> None:
    """건너뛰면 뒤 단계에서 새로 깨진 것이 앞의 실패에 가려진 채 올라간다."""
    for steps in _workflow(workflow)[1]:
        names = [step.get("name") for step in steps]
        if checks.TEST_STEPS[workflow] not in names:
            continue
        for step in steps[names.index(checks.TEST_STEPS[workflow]) + 1:]:
            if step["name"] != DOCS_STEP:
                assert step.get("if", "").startswith("${{ !cancelled() && steps.deps.outcome == 'success'"), step["name"]
        assert "deps" in [step.get("id") for step in steps] or names[-1] == checks.TEST_STEPS[workflow]


@pytest.mark.parametrize("workflow", checks.CHECKS)
def test_검사는_깨진_시험_이름_줄을_빼지_않는다(workflow: str) -> None:
    """이름은 FAILED · ERROR 줄에서 읽는데, `-rs` 처럼 적으면 pytest 가 그 줄을 뺀다. `-r` 을 적을 때는 f 와 E 도 적는다."""
    runs = [step["run"].replace("\\\n", " ") for steps in _workflow(workflow)[1] for step in steps]
    commands = [line for run in runs for line in run.splitlines() if "pytest" in line]
    assert commands
    assert all({"f", "E"} <= set(shown) for line in commands for shown in re.findall(r" -r ?(\w+)", line))


OLD_LINE = log_line("a", "Run tests", f"FAILED {OLD_TEST} - x")


def _ci_jobs(tests: str = "success", redis: str = "success", ui: str = "success") -> list[Any]:
    return [job("a", {"Run tests": tests, REDIS: redis, UI: ui})]


def _view(jobs: Any, log: str) -> Any:
    return lambda args: (0, log if "--log-failed" in args else json.dumps({"jobs": jobs}), "")


def _broken(workflow: str, jobs: Any, log: str = "", conclusion: str = "failure") -> Any:
    run = {"databaseId": 1, "workflowName": workflow, "status": "completed", "conclusion": conclusion}
    gh = _view(jobs, log)
    return checks.broken(gh, run, checks.jobs_of(gh, run))


def test_깨진_시험_이름은_실제_출력_꼴에서_뒤의_까닭을_떼고_읽는다() -> None:
    name = "tests/postgres/test_production_defect_board_pg.py::test_proddefect_01_round_trip_and_backfill"
    log = (
        log_line("pg-lane", "Run PostgreSQL lane", f"FAILED {name} - AssertionError: assert [1] == [2]")
        + log_line("pg-lane", "Run PostgreSQL lane", "ERROR tests/postgres/test_b.py::test_b[a - b] - KeyError: 'x[0] - y'")
        + log_line("pg-lane", "Run PostgreSQL lane", "  글 가운데 FAILED tests/postgres/test_c.py::test_c 가 있어도 이름이 아니다")
        + log_line("pg-lane", "Run PostgreSQL lane", "=========== 2 failed in 3.00s ===========")
    )
    found = checks.broken_names(log)
    assert set(found) == {("pg-lane", "Run PostgreSQL lane")}
    assert found["pg-lane", "Run PostgreSQL lane"] == {name, "tests/postgres/test_b.py::test_b[a - b]"}


def _harness_jobs(tests: str = "success", app: str = "success", refs: str = "success") -> list[Any]:
    return [job("harness", {"Run harness tests": tests, checks.APP_STEP: app}), job("broken-refs", {checks.REFS_STEP: refs})]


def test_이름을_적지_않는_단계가_깨지면_검사와_job_과_단계를_이름으로_쓴다() -> None:
    found = _broken(HARNESS_CI, _harness_jobs(app="failure"))
    assert found.names == {"Harness CI / harness / App import (APP_OK)"} and not found.unsure


def test_끊어진_곳은_줄_번호를_떼고_이름으로_쓴다() -> None:
    """남이 끊어 놓은 곳이 있어도 내가 새로 끊은 곳은 따로 보인다. 위쪽 글이 늘어 줄 번호만 밀린 것은 새것이 아니다."""
    def refs(*lines: str) -> set[str]:
        log = "".join(log_line("broken-refs", checks.REFS_STEP, line) for line in ("끊어진 곳 1개  템플릿 (474개)", *lines))
        found = _broken(HARNESS_CI, _harness_jobs(refs="failure"), log)
        assert not found.unsure
        return found.names

    old = refs("    templates/a.html:91 static/dist/x.js — 그런 파일이 없습니다")
    assert old == {"templates/a.html static/dist/x.js — 그런 파일이 없습니다"}
    assert refs("    templates/a.html:95 static/dist/x.js — 그런 파일이 없습니다") == old
    assert len(refs("    templates/a.html:91 static/dist/x.js — 그런 파일이 없습니다", "    foms/b.py:3 foms.c — 없습니다") - old) == 1
    # 깨진 시험의 코드 줄도 네 칸 들여 적히고 줄표가 있을 수 있다. 그것은 이름이 아니다
    code = log_line("harness", "Run harness tests", "    # 앞 커밋 — 여기서 갈린다")
    assert _broken(HARNESS_CI, _harness_jobs(tests="failure"), code).unsure
    # 검사가 도중에 멈춰 끊어진 곳을 하나도 적지 못했으면 가릴 수 없다
    assert _broken(HARNESS_CI, _harness_jobs(refs="failure"), log_line("broken-refs", checks.REFS_STEP, "Traceback")).unsure


@pytest.mark.parametrize("jobs, log, conclusion", [
    (_ci_jobs(), "", "cancelled"),
    (_ci_jobs(), "", "timed_out"),
    ([job("a", {"설치": "failure", "Run tests": "skipped"})], "", "failure"),
    (_ci_jobs("failure"), "", "failure"),
    (_ci_jobs("failure"), log_line("a", "Run tests", "ERROR tests/domains/test_x.py - ImportError: y"), "failure"),
    ([job("a", {"Run tests": "cancelled"}, "cancelled")], "", "failure"),
    ([], "", "failure"),
    (_ci_jobs("failure", "skipped", "skipped"), OLD_LINE, "failure"),
    (_ci_jobs("failure", "failure"), OLD_LINE, "failure"),
    (_ci_jobs("failure", "failure"), log_line("a", REDIS, f"FAILED {NEW_TEST} - x"), "failure"),
], ids=["취소", "시간 초과", "시험 전에 멈춤", "이름 없음", "파일을 읽다가 멈춤", "job 이 취소됨", "자세한 결과 없음",
        "뒤 단계를 건너뜀", "뒤 단계의 이름 없음", "본 시험의 이름 없음"])
def test_돌지_못한_시험이_있을_수_있으면_못_가른다고_적는다(jobs: Any, log: str, conclusion: str) -> None:
    found = _broken(CI, jobs, log, conclusion)
    assert found.unsure and found.names


@pytest.mark.parametrize("step", ["Run tests", "UNKNOWN STEP"])  # gh 가 단계 이름을 못 적는 때가 있다
def test_시험이_깨졌고_이름도_있으면_가를_수_있다(step: str) -> None:
    found = _broken(CI, _ci_jobs("failure"), log_line("a", step, f"FAILED {OLD_TEST} - x"))
    assert found.names == {OLD_TEST} and not found.unsure


def test_두_단계가_함께_깨지면_두_단계의_이름을_모두_모은다() -> None:
    found = _broken(CI, _ci_jobs("failure", "success", "failure"), OLD_LINE + log_line("a", UI, f"FAILED {NEW_TEST} - x"))
    assert found.names == {OLD_TEST, NEW_TEST} and not found.unsure


# --- 바탕 커밋 -----------------------------------------------------------------------------------
def _base(rows: list[tuple[str, str, Result]], commits: tuple[str, ...] = (BASE, OLDER)) -> Any:
    hub = FakeGitHub()
    hub.base[CI] = rows
    return checks.broken_at_base(hub.gh, CI, list(commits))


def test_바탕이_문서만_고친_푸시면_시험을_돌린_앞_커밋까지_거슬러_간다() -> None:
    found = _base([(BASE, "completed", docs_only(CI)), (OLDER, "completed", broke(OLD_TEST))])
    assert (found.state, found.names) == ("ok", {OLD_TEST})
    # 음성 대조: 바탕이 시험을 실제로 돌려 통과했으면 앞 커밋의 실패는 물려받은 것이 아니다
    assert _base([(BASE, "completed", Result()), (OLDER, "completed", broke(OLD_TEST))]).names == set()


@pytest.mark.parametrize("rows, state", [
    ([(BASE, "in_progress", Result())], "running"),
    ([(OLDER, "completed", Result())], "running"),  # 바탕의 검사가 아직 목록에 없다. 앞 커밋으로 대신하지 않는다
    ([(BASE, "completed", Result("cancelled"))], "unknown"),
    ([(BASE, "completed", docs_only(CI))], "unknown"),
    ([(BASE, "completed", Result("failure", jobs="못 읽음"))], "unknown"),
])
def test_바탕_결과가_없거나_덜_끝났으면_통과로_치지_않는다(rows: list[tuple[str, str, Result]], state: str) -> None:
    assert _base(rows).state == state


def test_푸시가_아닌_검사는_바탕으로_쓰지_않는다() -> None:
    row = {"databaseId": 1, "event": "dynamic", "headSha": BASE, "status": "completed", "conclusion": "success", "workflowName": CI}
    assert checks.broken_at_base(lambda args: (0, json.dumps([row]), ""), CI, [BASE]).state == "running"
