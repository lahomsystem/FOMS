"""git 을 띄우지 않고 `.git` 을 읽어 git 폴더 · HEAD reflog 를 찾는다(2026-12-17 훅 빠르게).

훅 한 번에 git 프로세스 하나가 50~110ms 다(Windows). 창 열 때 훅은 공유 git 폴더를 찾느라,
커밋 뒤 훅은 HEAD reflog 를 읽느라 git 을 띄웠다. 둘 다 `.git` 안 파일을 읽으면 같은 답이 나온다.

못 읽거나 꼴이 낯설면 늘 None 을 돌려준다 — 부르는 쪽은 그때 예전처럼 git 에 묻는다.
`GIT_DIR` · `GIT_COMMON_DIR` · `GIT_WORK_TREE` 가 걸려 있으면 git 이 `.git` 대신 그것을 따르므로 직접 읽지 않는다.
"""
from __future__ import annotations

import os
from pathlib import Path

#: 이 값이 걸려 있으면 git 이 `.git` 대신 이것을 따른다 — 그때는 직접 읽지 않고 git 에 묻는다.
GIT_ENV = ("GIT_DIR", "GIT_COMMON_DIR", "GIT_WORK_TREE")
#: reflog 파일이 이보다 크면 직접 읽지 않는다(git 에 맡긴다).
REFLOG_MAX_BYTES = 8 * 1024 * 1024


def read_line(path: Path) -> str | None:
    """파일 첫 내용(앞뒤 공백을 뺀 것). 못 읽거나 비었으면 None."""
    try:
        return path.read_text(encoding="utf-8").strip() or None
    except (OSError, UnicodeDecodeError):
        return None


def git_dir(wt: str | Path) -> Path | None:
    """작업 폴더 `wt` 의 git 폴더(`git rev-parse --absolute-git-dir` 와 같은 답). 못 찾으면 None.

    - `.git` 이 폴더(메인 체크아웃): 그 폴더.
    - `.git` 이 파일(`gitdir: <경로>` — worktree): 그 경로(상대 경로면 `wt` 기준).
    `wt` 는 작업 폴더 맨 위여야 한다(그 아래 폴더면 `.git` 이 없어 None).
    """
    if any(os.environ.get(name) for name in GIT_ENV):
        return None
    wt = Path(wt)
    dotgit = wt / ".git"
    if dotgit.is_dir():
        return dotgit
    if not dotgit.is_file():
        return None
    line = read_line(dotgit)
    if not line or not line.startswith("gitdir:"):
        return None
    gitdir = Path(line[len("gitdir:"):].strip())
    if not gitdir.is_absolute():
        gitdir = wt / gitdir
    return gitdir if gitdir.is_dir() else None


def common_dir(wt: str | Path) -> Path | None:
    """작업 폴더 `wt` 의 공유 git 폴더(`git rev-parse --git-common-dir` 와 같은 답). 못 찾으면 None.

    git 폴더 안에 `commondir` 가 있으면 그것을 따른다(상대 경로면 git 폴더 기준). 없으면 git 폴더 자신이다.
    """
    gitdir = git_dir(wt)
    if gitdir is None:
        return None
    marker = gitdir / "commondir"
    common = read_line(marker)
    if common is None:
        if marker.exists():
            return None  # 있는데 못 읽음(잠김 · 글자 깨짐) — worktree 자기 폴더로 잘못 답하지 않고 git 에 맡긴다
        return gitdir if (gitdir / "HEAD").is_file() else None
    path = Path(common)
    path = path if path.is_absolute() else gitdir / path
    return path if path.is_dir() else None


def index_file(wt: str | Path) -> Path | None:
    """작업 폴더 `wt` 의 index 파일(`git rev-parse --git-path index` 와 같은 답 — worktree 면 그 worktree 의 것).

    `GIT_INDEX_FILE` 이 걸려 있으면 git 이 그것을 따르므로 None(부르는 쪽이 git 에 묻는다). git 폴더를 못 찾아도 None.
    """
    if os.environ.get("GIT_INDEX_FILE"):
        return None
    gitdir = git_dir(wt)
    return None if gitdir is None else gitdir / "index"


def head_reflog(wt: str | Path, limit: int) -> list[tuple[str, str, str]] | None:
    """HEAD reflog 최근 `limit` 줄(새것부터) — (커밋 번호, `HEAD@{<unix 초>}`, 동작 글).

    `git log -g -n <limit> --date=unix --format=%H%x09%gd%x09%gs HEAD` 와 같은 답이다. 파일 한 줄은
    `<옛 번호> <새 번호> <이름> <<메일>> <unix 초> <시간대>\\t<동작 글>` 이다. 못 읽거나, 비었거나, 꼴이 낯선 줄이
    하나라도 있으면 None(부르는 쪽이 git 에 묻는다).
    """
    gitdir = git_dir(wt)
    if gitdir is None:
        return None
    path = gitdir / "logs" / "HEAD"
    try:
        if path.stat().st_size > REFLOG_MAX_BYTES:
            return None
        text = path.read_bytes().decode("utf-8", "replace")
    except OSError:
        return None
    rows: list[tuple[str, str, str]] = []
    for line in reversed(text.rstrip("\n").split("\n")):
        if len(rows) >= limit:
            break
        head, _tab, subject = line.rstrip("\r").partition("\t")  # 동작 글이 없으면 탭도 없다(`worktree add` 첫 줄 등) — git 도 빈 글
        parts = head.split(" ")
        if len(parts) < 5 or not parts[-2].isdigit() or not parts[1].isalnum() or not parts[1].strip("0"):
            return None  # 낯선 줄 · 지운 줄(새 번호 0) 등 — git 이 어떻게 보여 줄지 따지지 않고 git 에 맡긴다
        rows.append((parts[1], f"HEAD@{{{parts[-2]}}}", subject))
    return rows or None  # 빈 reflog 는 git 길도 None(빈 출력)이다
