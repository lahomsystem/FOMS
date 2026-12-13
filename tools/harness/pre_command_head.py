"""커밋을 만드는 git 명령이 돌기 전의 HEAD 를 적어 두고, 돈 뒤에 꺼내 읽는다.

설계서 `docs/specs/2026-12-09-guard-wrapper-and-ledger-attribution_SPEC.md` F3.

원장 기록 훅은 "방금(5분 안) 생긴 커밋"을 내 커밋으로 쳤다. 내 `git commit` 이 실패한 때
같은 폴더에서 다른 세션이 막 커밋했으면, 그 남의 커밋이 내 것으로 적혔다. 이제 안전장치 훅(PreToolUse)이
명령이 돌기 전에 그 저장소의 HEAD 를 이 파일에 적고, 기록 훅(PostToolUse)이 그 뒤에 생긴 reflog 줄만 센다.

파일은 메인의 `docs/harness/runtime/pre_head_<해시>.json` — 세션 · 저장소 · 명령마다 따로이고 git 이 보지 않는다
(`.gitignore`). 여기서 일어난 실패는 호출한 훅이 삼키고 기록으로 남긴다 — 안전장치 판정은 바뀌지 않는다.
"""
from __future__ import annotations

import json
import os
import tempfile
import time

from atomic_replace import replace_with_retry
from effective_repo import _git, resolve_repo_root
from paths import HARNESS_RUNTIME_DIR
from record_git_commit_ledger import recorded_git_actions

PRE_HEAD_PREFIX = "pre_head_"
#: 이보다 오래된 적어 둔 파일은 다음 적기 때 치운다(돈 뒤 훅이 못 불린 명령의 찌꺼기).
PRE_HEAD_MAX_AGE_SECONDS = 24 * 3600
#: 적은 지 이보다 오래된 파일은 읽어도 쓰지 않는다 — 막힌 명령이 남긴 옛 HEAD 가 나중 명령에 섞이지 않게(None → 옛 어림 방식).
PRE_HEAD_MAX_USE_SECONDS = 600


def head_of(repo_root: str) -> str | None:
    """저장소의 HEAD 전체 SHA. 아직 커밋이 없는 저장소는 빈 글자, 저장소가 아니거나 못 읽으면 None."""
    head = _git(repo_root, "rev-parse", "--verify", "--quiet", "HEAD")
    if head is not None:
        return head
    return "" if _git(repo_root, "rev-parse", "--git-dir") is not None else None


def command_repo(command: str, actions: tuple[str, ...], payload_cwd: str | None, project_root: str) -> str | None:
    """커밋 명령이 도는 저장소 루트. 해석할 수 없으면 None(적지도 읽지도 않는다).

    안전장치 훅과 기록 훅이 같은 길로 찾아야 같은 파일을 가리킨다 — 둘 다 이 함수를 쓴다.
    """
    from guard_policy import git_command_dir  # type: ignore[import-not-found]

    return resolve_repo_root(
        git_command_dir(command, actions[0]), base=payload_cwd or project_root, reference_root=project_root
    )


def shell_repo(command: str, payload_cwd: str | None, project_root: str) -> str | None:
    """Bash 명령이 실제로 도는 저장소 루트. 해석할 수 없거나 origin 이 다른 저장소면 None.

    커밋류 git 동작(commit · cherry-pick · revert · merge)이 있으면 `command_repo()` 를 그대로 부르고,
    없으면 명령이 처음 `cd` · `pushd` 한 폴더(없으면 훅 입력 cwd)를 같은 `resolve_repo_root()` 에 넘긴다.
    """
    actions = recorded_git_actions(command)
    if actions:
        return command_repo(command, actions, payload_cwd, project_root)
    from guard_policy import first_cd_dir  # type: ignore[import-not-found]

    return resolve_repo_root(
        first_cd_dir(command), base=payload_cwd or project_root, reference_root=project_root
    )


def _state_path(project_root: str, session_id: str | None, command: str) -> str:
    """상태 파일 경로 — 열쇠는 (세션, 명령 글)뿐이다. 저장소는 파일 안에 적어 뒤 훅이 다시 찾지 않게 한다."""
    import hashlib

    raw = "\x00".join((session_id or "", command or ""))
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
    path = _state_path(project_root, session_id, command)
    folder = os.path.dirname(path)
    os.makedirs(folder, exist_ok=True)
    _prune(folder, time.time() if now is None else now)
    fd, tmp = tempfile.mkstemp(dir=folder, prefix=PRE_HEAD_PREFIX, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump({"head": head, "repo": repo_root}, handle)
        replace_with_retry(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
    return True


def take_pre_state(
    project_root: str, session_id: str | None, command: str, *, now: float | None = None
) -> tuple[str, str | None] | None:
    """적어 둔 ``(돌기 전 HEAD, 저장소 루트)`` 를 읽고 파일을 지운다. 없거나 깨졌거나 10분이 넘었으면 None.

    HEAD 가 빈 글자면 그때 아직 커밋이 없던 저장소다. 저장소 루트는 앞 훅이 찾아 적어 둔 것이라 뒤 훅이 다시 찾지 않아도 된다.
    """
    path = _state_path(project_root, session_id, command)
    state: tuple[str, str | None] | None = None
    try:
        age = (time.time() if now is None else now) - os.path.getmtime(path)
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
        head, repo = data.get("head"), data.get("repo")
        if age <= PRE_HEAD_MAX_USE_SECONDS and isinstance(head, str):
            state = (head, repo if isinstance(repo, str) and repo else None)
    except (OSError, ValueError, AttributeError):
        state = None
    try:
        os.remove(path)
    except OSError:
        pass
    return state
