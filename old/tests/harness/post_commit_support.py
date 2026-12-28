"""원장 기록 시험이 함께 쓰는 도구 — 임시 저장소 · 훅 깔기 · 원장 읽기(설계서 2026-12-22 2.2절).

모두 임시 저장소에서 진짜 git 으로 돈다. 하네스 스크립트도 임시 메인 폴더에 베껴 두고 그쪽 것을 부르므로
진짜 저장소의 훅 · 원장 · 로그는 건드리지 않는다.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
HARNESS = REPO_ROOT / "tools" / "harness"
if str(HARNESS) not in sys.path:
    sys.path.insert(0, str(HARNESS))

import post_rewrite_hook as prh  # noqa: E402
import record_git_commit_ledger as rgcl  # noqa: E402
import session_commit_ledger as scl  # noqa: E402

SID = "sess-post-commit-test"
OTHER = "sess-someone-else"
SESSION_ENV = "CLAUDE_CODE_SESSION_ID"
RUNTIME = Path("docs") / "harness" / "runtime"


def _git(
    cwd: Path, *args: str, sid: str | None = SID, check: bool = True, age: int = 0, at: int | None = None
) -> subprocess.CompletedProcess:
    """창 번호 `sid` 로 git 을 돌린다. None 이면 창 번호 없이 돌린다. `age` 초 전에 한 일로 기록한다.

    `at`(unix 초)을 주면 그때 한 일로 못 박는다. 거의 동시에 한 두 커밋을 PC 빠르기와 상관없이 만들 때 쓴다.
    """
    env = {k: v for k, v in os.environ.items() if k != SESSION_ENV and not k.startswith("GIT_")}
    env["GIT_EDITOR"] = "true"
    if sid is not None:
        env[SESSION_ENV] = sid
    if age or at is not None:
        env["GIT_COMMITTER_DATE"] = f"{int(time.time()) - age if at is None else at} +0900"
    return subprocess.run(["git", *args], cwd=cwd, env=env, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", check=check)


def _head(cwd: Path) -> str:
    return _git(cwd, "rev-parse", "HEAD").stdout.strip()


def _top_line(cwd: Path) -> str:
    return _git(cwd, "reflog", "-1", "--format=%gs").stdout.strip()


def _write_commit(
    cwd: Path, name: str, text: str | None = None, *, sid: str | None = SID, msg: str = "", age: int | None = None,
    at: int | None = None,
) -> str:
    """파일 하나를 커밋한다. 창 번호가 없으면(`sid=None`) 한 시간 전부터 있던 커밋으로 만든다."""
    age = (0 if sid else 3600) if age is None else age
    (cwd / name).write_text(text if text is not None else name, encoding="utf-8")
    _git(cwd, "add", name, sid=sid)
    _git(cwd, "commit", "-q", "-m", msg or name, sid=sid, age=age, at=at)
    return _head(cwd)


def _made(root: Path, sid: str = SID) -> list[str]:
    return scl.session_shas(str(root), sid)


def _brought(root: Path, sid: str = SID) -> list[str]:
    return scl.session_imported_shas(str(root), sid)


def _everything(root: Path) -> set[str]:
    """누구 것이든, 어느 칸이든 원장에 적힌 번호 전부."""
    sessions = scl.load_ledger(str(root))["sessions"].values()
    return {sha for entry in sessions for field in ("shas", "imported") for sha in entry.get(field) or []}


def _log(root: Path) -> str:
    path = root / RUNTIME / "record_post_commit.log"
    return path.read_text(encoding="utf-8") if path.is_file() else ""


@pytest.fixture(autouse=True)
def _plain_env(monkeypatch):
    """시험을 돌리는 창의 번호와 git 환경변수가 섞여 들지 않게 치운다."""
    monkeypatch.delenv(SESSION_ENV, raising=False)
    for name in [k for k in os.environ if k.startswith("GIT_")]:
        monkeypatch.delenv(name)


@pytest.fixture()
def empty(tmp_path: Path) -> Path:
    """커밋이 아직 없는 메인 저장소. 하네스 스크립트를 베껴 두고 두 훅을 깔았다."""
    main = tmp_path / "main"
    _git(tmp_path, "init", "-q", "-b", "deploy", str(main))
    for key, value in (("user.name", "t"), ("user.email", "t@example.invalid"), ("core.autocrlf", "false"),
                       ("commit.gpgsign", "false")):
        _git(main, "config", key, value)
    target = main / "tools" / "harness"
    target.mkdir(parents=True)
    for script in HARNESS.glob("*.py"):
        shutil.copy(script, target / script.name)
    (main / ".git" / "info").mkdir(exist_ok=True)
    (main / ".git" / "info" / "exclude").write_text("/tools/\n/docs/\n", encoding="utf-8")
    prh.ensure(main)
    return main


@pytest.fixture()
def repo(empty: Path) -> Path:
    """첫 커밋이 있는 메인 저장소. 첫 커밋은 창 번호 없이 만들어 원장에는 없다."""
    _write_commit(empty, "base.txt", sid=None)
    return empty


def _other_branch_commit(repo: Path, name: str, text: str) -> str:
    """다른 창이 1분 전에 `side` 가지에서 만든 커밋. 끝나면 `deploy` 로 돌아온다.

    방금 만든 것으로 두면 같은 초에 `cherry-pick` 했을 때 커밋 번호까지 똑같아져 시험이 가끔 실패한다.
    """
    _git(repo, "checkout", "-q", "-b", "side", sid=OTHER)
    sha = _write_commit(repo, name, text, sid=OTHER, age=60)
    _git(repo, "checkout", "-q", "deploy", sid=OTHER)
    return sha


def _start_topic(repo: Path, sid: str) -> list[str]:
    """`sid` 창이 `topic` 가지에 커밋 둘을 만들고, `deploy` 에는 다른 커밋을 하나 더 얹는다."""
    _git(repo, "checkout", "-q", "-b", "topic", sid=sid)
    olds = [_write_commit(repo, "t1.txt", sid=sid), _write_commit(repo, "a.txt", "가지 글", sid=sid)]
    _git(repo, "checkout", "-q", "deploy", sid=sid)
    return olds


def _command_hook(root: Path, main: Path, command: str, pre_head: str | None, sid: str = SID, output: str = "") -> bool:
    """Claude 의 명령 뒤 훅이 하는 일."""
    return rgcl.record_head_commit(str(root), sid, command, output, main_root=str(main), pre_head=pre_head)


@pytest.fixture()
def no_wait(monkeypatch) -> list[float]:
    """명령 뒤 훅이 기다린 시간만 모으고 실제로 쉬지는 않는다."""
    waits: list[float] = []
    monkeypatch.setattr(rgcl.time, "sleep", waits.append)
    return waits
