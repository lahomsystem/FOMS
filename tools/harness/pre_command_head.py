"""커밋을 만드는 git 명령이 돌기 전의 HEAD 를 적어 두고, 돈 뒤에 꺼내 읽는다.

설계서 `docs/specs/2026-12-09-guard-wrapper-and-ledger-attribution_SPEC.md` F3.

원장 기록 훅은 "방금(5분 안) 생긴 커밋"을 내 커밋으로 쳤다. 내 `git commit` 이 실패한 때
같은 폴더에서 다른 세션이 막 커밋했으면, 그 남의 커밋이 내 것으로 적혔다. 이제 안전장치 훅(PreToolUse)이
명령이 돌기 전에 그 저장소의 HEAD 를 이 파일에 적고, 기록 훅(PostToolUse)이 그 뒤에 생긴 reflog 줄만 센다.

파일은 메인의 `docs/harness/runtime/pre_head_<해시>.json` — 세션 · 저장소 · 명령마다 따로이고 git 이 보지 않는다
(`.gitignore`). 여기서 일어난 실패는 호출한 훅이 삼키고 기록으로 남긴다 — 안전장치 판정은 바뀌지 않는다.
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import time

from paths import HARNESS_RUNTIME_DIR
from record_git_commit_ledger import recorded_git_actions

PRE_HEAD_PREFIX = "pre_head_"
#: 이보다 오래된 적어 둔 파일은 다음 적기 때 치운다(돈 뒤 훅이 못 불린 명령의 찌꺼기).
PRE_HEAD_MAX_AGE_SECONDS = 24 * 3600
#: 적은 지 이보다 오래된 파일은 읽어도 쓰지 않는다 — 막힌 명령이 남긴 옛 HEAD 가 나중 명령에 섞이지 않게(None → 옛 어림 방식).
PRE_HEAD_MAX_USE_SECONDS = 600


def _git(repo_root: str, *args: str) -> subprocess.CompletedProcess | None:
    try:
        return subprocess.run(
            ["git", "-C", repo_root, *args],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=15,
        )
    except (OSError, subprocess.SubprocessError):
        return None


def head_of(repo_root: str) -> str | None:
    """저장소의 HEAD 전체 SHA. 아직 커밋이 없는 저장소는 빈 글자, 저장소가 아니거나 못 읽으면 None."""
    proc = _git(repo_root, "rev-parse", "--verify", "--quiet", "HEAD")
    if proc is None:
        return None
    if proc.returncode == 0:
        return (proc.stdout or "").strip() or None
    probe = _git(repo_root, "rev-parse", "--git-dir")
    return "" if probe is not None and probe.returncode == 0 else None


def command_repo(command: str, actions: tuple[str, ...], payload_cwd: str | None, project_root: str) -> str | None:
    """커밋 명령이 도는 저장소 루트. 해석할 수 없으면 None(적지도 읽지도 않는다).

    안전장치 훅과 기록 훅이 같은 길로 찾아야 같은 파일을 가리킨다 — 둘 다 이 함수를 쓴다.
    """
    try:
        from effective_repo import resolve_repo_root  # type: ignore[import-not-found]
        from guard_policy import git_command_dir  # type: ignore[import-not-found]
    except ImportError:  # 메인 체크아웃이 뒤처져 도우미가 없으면 예전처럼 메인 기준
        return project_root
    return resolve_repo_root(
        git_command_dir(command, actions[0]), base=payload_cwd or project_root, reference_root=project_root
    )


def _state_path(project_root: str, session_id: str | None, repo_root: str, command: str) -> str:
    raw = "\0".join((session_id or "", os.path.normcase(os.path.abspath(repo_root)), command or ""))
    digest = hashlib.sha1(raw.encode("utf-8", "replace")).hexdigest()[:24]
    return os.path.join(project_root, HARNESS_RUNTIME_DIR, f"{PRE_HEAD_PREFIX}{digest}.json")


def _prune(directory: str, now: float) -> None:
    try:
        names = os.listdir(directory)
    except OSError:
        return
    for name in names:
        if not name.startswith(PRE_HEAD_PREFIX):
            continue
        path = os.path.join(directory, name)
        try:
            if now - os.path.getmtime(path) > PRE_HEAD_MAX_AGE_SECONDS:
                os.remove(path)
        except OSError:
            continue


def note_command_start(
    project_root: str,
    session_id: str | None,
    command: str,
    payload_cwd: str | None,
    *,
    now: float | None = None,
) -> bool:
    """원장에 적을 git 동작(commit · cherry-pick · revert · merge)이 든 명령이면 돌기 전 HEAD 를 적는다.

    반환: 적었으면 True. 해당 명령이 아니거나 저장소 · HEAD 를 못 읽으면 False(예외는 호출부가 처리).
    """
    actions = recorded_git_actions(command)
    if not actions:
        return False
    repo_root = command_repo(command, actions, payload_cwd, project_root)
    if repo_root is None:
        return False
    head = head_of(repo_root)
    if head is None:
        return False
    path = _state_path(project_root, session_id, repo_root, command)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    _prune(os.path.dirname(path), time.time() if now is None else now)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as handle:
        json.dump({"head": head, "repo": repo_root}, handle)
    os.replace(tmp, path)
    return True


def take_pre_head(
    project_root: str, session_id: str | None, repo_root: str, command: str, *, now: float | None = None
) -> str | None:
    """적어 둔 HEAD 를 읽고 파일을 지운다. 없거나 깨졌거나 10분이 넘었으면 None, 아직 커밋이 없던 저장소는 빈 글자."""
    path = _state_path(project_root, session_id, repo_root, command)
    try:
        age = (time.time() if now is None else now) - os.path.getmtime(path)
        with open(path, encoding="utf-8") as handle:
            head = json.load(handle).get("head")
        if age > PRE_HEAD_MAX_USE_SECONDS:
            head = None
    except (OSError, ValueError, AttributeError):
        head = None
    try:
        os.remove(path)
    except OSError:
        pass
    return head if isinstance(head, str) else None
