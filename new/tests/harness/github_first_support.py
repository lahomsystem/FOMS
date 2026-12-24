"""가짜 GitHub — 임시 브랜치를 올리면 검사 셋이 돌고, 시계는 잠을 청할 때만 간다. 진짜 gh 도 진짜 잠도 없다."""
from __future__ import annotations

import json
import subprocess
import sys
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any

HARNESS = Path(__file__).resolve().parents[2] / "tools" / "harness"
if str(HARNESS) not in sys.path:
    sys.path.insert(0, str(HARNESS))

import github_checks as checks  # noqa: E402
import github_first as first  # noqa: E402

CI, HARNESS_CI, PG = checks.CHECKS
SHA, BASE, OLDER = "a" * 40, "b" * 40, "c" * 40
SID = "cd428df6-1111-2222"
NOW = datetime(2026, 12, 24, 10, 30)
OLD_TEST = "tests/domains/test_old.py::test_old"
NEW_TEST = "tests/domains/test_new.py::test_new[a b]"


def job(name: str, steps: dict[str, str], conclusion: str = "") -> dict[str, Any]:
    """`gh run view --json jobs` 의 job 하나. 결론을 안 적으면 단계에서 정한다."""
    conclusion = conclusion or ("failure" if "failure" in steps.values() else "success")
    return {
        "name": name, "status": "completed", "conclusion": conclusion,
        "steps": [{"name": n, "status": "completed", "conclusion": c, "number": i} for i, (n, c) in enumerate(steps.items(), 1)],
    }


def log_line(job_name: str, step: str, text: str) -> str:
    return f"{job_name}\t{step}\t2026-12-23T08:54:40.3791397Z {text}\n"


class Result:
    """검사 하나가 끝난 모습."""

    def __init__(self, conclusion: str = "success", failed: tuple[str, ...] = (), jobs: Any = None, log: str = "") -> None:
        self.conclusion, self.failed, self.jobs, self.log = conclusion, failed, jobs, log

    def jobs_for(self, workflow: str) -> Any:
        others = {step: "success" for step in checks.OTHER_STEPS[workflow]}
        return self.jobs if self.jobs is not None else [job("job", {checks.TEST_STEPS[workflow]: self.conclusion, **others})]

    def log_for(self, workflow: str) -> str:
        return self.log or "".join(log_line("job", checks.TEST_STEPS[workflow], f"FAILED {t} - AssertionError: x") for t in self.failed)


def broke(*tests: str) -> Result:
    return Result("failure", tests)


def docs_only(workflow: str) -> Result:
    return Result(jobs=[job("job", {checks.TEST_STEPS[workflow]: "skipped"}, "success")])


class FakeGitHub:
    """git 과 gh 를 함께 흉내 낸다. `real_git` 을 주면 git 은 진짜로 부르고 임시 브랜치가 오간 것만 지켜본다."""

    def __init__(self, real_git: Callable[..., Any] | None = None) -> None:
        self.real_git = real_git
        self.t, self.takes = 0.0, 100.0  # 지금 시각, 검사가 끝나기까지 걸리는 시간
        self.starts: dict[str, float] = {}  # 검사가 목록에 나타나는 때(기본은 바로)
        self.never: set[str] = set()  # 끝내 나타나지 않는 검사
        self.results: dict[str, Result] = {name: Result() for name in checks.CHECKS}
        self.base: dict[str, list[tuple[str, str, Result]]] = {n: [(BASE, "completed", Result())] for n in checks.CHECKS}
        self.commits = [BASE, OLDER]
        self.ready_answer: tuple[bool, str] = (True, "")
        self.list_fails = False
        self.push_fails = False
        self.remote: dict[str, float] = {}  # 원격에 있는 임시 브랜치 → 올라온 때
        self.used: dict[str, tuple[str, float]] = {}  # 한 번이라도 올라온 이름 → (커밋, 때)
        self.deleted: list[str] = []
        self.cancelled: list[str] = []
        self.writes: list[tuple[str, ...]] = []  # 바깥을 바꾸는 부름 전부
        self.said: list[str] = []
        self.on_sleep: Callable[[], Any] = lambda: None
        self._ids: dict[str, tuple[str, Result]] = {}

    def outside(self) -> first.Outside:
        return first.Outside(
            git=self.git, gh=self.gh, ready=lambda: self.ready_answer, clock=lambda: self.t, sleep=self.sleep,
            now=lambda: NOW, say=self.said.append,
        )

    def sleep(self, seconds: float) -> None:
        self.t += seconds
        assert self.t < 5000, "기다리기가 끝나지 않습니다"
        self.on_sleep()

    @property
    def text(self) -> str:
        return "\n".join(self.said)

    # --- git ---------------------------------------------------------------------------------
    def git(self, root: str, *args: str) -> "subprocess.CompletedProcess[str]":
        code, out, err = 0, "", ""
        if args[0] == "push":
            self.writes.append(args)
            name = args[-1].rpartition("refs/heads/")[2]
            if "--delete" in args:
                self.deleted.append(name)
                code = 0 if self.remote.pop(name, None) is not None else 1
            elif name.startswith(first.PREFIX):
                if self.push_fails:
                    return subprocess.CompletedProcess(args, 128, "", "fatal: unable to access: Empty reply from server\n")
                assert name not in self.used, "이미 쓴 이름을 다시 썼습니다"
                self.remote[name] = self.t
                self.used[name] = (args[-1].split(":")[0], self.t)
        elif args[0] == "ls-remote":
            out = "".join(f"{SHA}\trefs/heads/{name}\n" for name in self.remote)
        elif args[0] == "rev-list":
            out = "\n".join(self.commits)
        if self.real_git:
            return self.real_git(root, *args)
        return subprocess.CompletedProcess(args, code, out, err)

    # --- gh ----------------------------------------------------------------------------------
    def gh(self, args: list[str]) -> tuple[int, str, str]:
        verb = args[1]
        if verb == "cancel":
            self.writes.append(("gh", *args))
            self.cancelled.append(args[2])
            return 0, "", ""
        if verb == "view":
            workflow, result = self._ids[args[2]]
            if "--log-failed" in args:
                return 0, result.log_for(workflow), ""
            jobs = result.jobs_for(workflow)
            return (1, "", "HTTP 502") if jobs == "못 읽음" else (0, json.dumps({"jobs": jobs}), "")
        assert verb == "list", args
        if self.list_fails:
            return 1, "", "HTTP 401: Bad credentials"
        branch = args[args.index("--branch") + 1]
        return 0, json.dumps(self._deploy(args) if branch == "deploy" else self._trial(branch, args)), ""

    def _run(self, number: str, workflow: str, sha: str, status: str, result: Result, event: str = "push") -> dict[str, Any]:
        self._ids[number] = (workflow, result)
        done = status == "completed"
        return {"databaseId": int(number), "event": event, "headSha": sha, "status": status,
                "conclusion": result.conclusion if done else "", "workflowName": workflow}

    def _deploy(self, args: list[str]) -> list[dict[str, Any]]:
        workflow = args[args.index("--workflow") + 1]
        at = checks.CHECKS.index(workflow)
        return [self._run(f"{9000 + at * 100 + i}", workflow, sha, status, res) for i, (sha, status, res) in enumerate(self.base[workflow])]

    def _trial(self, branch: str, args: list[str]) -> list[dict[str, Any]]:
        sha, since = self.used.get(branch, ("", 0.0))
        if sha != args[args.index("--commit") + 1]:
            return []
        found = []
        for i, name in enumerate(checks.CHECKS):
            if name in self.never or self.t - since < self.starts.get(name, 0.0):
                continue
            number = str(1000 + 10 * list(self.used).index(branch) + i)
            done = self.t - since >= self.takes
            gone = number in self.cancelled and not done
            result = Result("cancelled") if gone else self.results[name]
            found.append(self._run(number, name, sha, "completed" if done or gone else "in_progress", result))
        return found
