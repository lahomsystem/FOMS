"""`git status` 부르기(edits_bash.py 에서 나눔 — 500줄 넘지 않게, 12-14).

셸 명령 앞뒤 훅이 저장소 전체에서 바뀐 경로를 잰다. 훅 걸린 시간을 줄이려고 `prefetch_status` 로 먼저 띄워 두고
그동안 장부 감시 같은 다른 일을 한 뒤 `git_status` 가 결과를 받는다. 명령 · 폴더 · 결과 읽기는 바로 부를 때와 같다.
`edits_bash` 가 이 이름들을 그대로 다시 내보낸다(시험은 `edits_bash.git_status` 를 바꿔 끼운다).
"""
from __future__ import annotations

import os
import subprocess
import time

GIT_TIMEOUT = 10
DROP_WAIT = 0.2  # 쓰지 않은 미리 띄운 git 을 죽인 뒤 거두기를 기다리는 상한(초)


class StatusFailed(list):
    """`git status` 를 못 부른 빈 결과. 바뀐 것 없는 저장소(그냥 빈 목록)와 가른다(`edits_shell.baseline`)."""


#: 미리 띄워 둔 `git status`(저장소 → (프로세스, 띄운 때)). 훅 한 번 안에서만 산다 — 쓰지 않은 것은 `drop_prefetch` 가 거둔다.
_PREFETCH: dict[str, tuple[subprocess.Popen, float]] = {}
_STATUS_CMD = ("git", "status", "--porcelain", "-z", "--untracked-files=all")


def _spawn_status(repo: str) -> tuple[subprocess.Popen, float]:
    started = time.monotonic()
    # 미리 띄운 것을 쓰지 않게 되면 죽이므로 index.lock 을 잡지 않게 한다(읽기만 하는 status 와 결과는 같다)
    env = dict(os.environ, GIT_OPTIONAL_LOCKS="0")
    return subprocess.Popen(list(_STATUS_CMD), cwd=repo, env=env, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE), started


def prefetch_status(repo: str | None) -> None:
    """`git status` 를 먼저 띄워 두고 그동안 다른 일을 한다(훅 걸린 시간 줄이기, 12-14). 결과는 다음
    `git_status(repo, …)` 가 받는다 — 명령 · 폴더 · 결과 읽기는 바로 부를 때와 같다. 못 띄우면 그때 다시 띄운다."""
    if not repo or repo in _PREFETCH:
        return
    try:
        _PREFETCH[repo] = _spawn_status(repo)
    except (OSError, subprocess.SubprocessError):
        pass


def drop_prefetch() -> None:
    """받아 가지 않은 미리 띄운 `git status` 를 끝내고 거둔다.

    죽이기(`kill`)는 늘 하고, 거두기는 `DROP_WAIT` 초까지만 기다린다 — 죽인 프로세스가 바로 안 끝나도 훅이 그것을
    기다리느라 늦어지지 않게 한다(죽였으니 남아 돌지 않는다)."""
    while _PREFETCH:
        _, (proc, _started) = _PREFETCH.popitem()
        _kill_and_reap(proc)


def _kill_and_reap(proc: subprocess.Popen) -> None:
    """프로세스를 죽이고 `DROP_WAIT` 초까지만 거두기를 기다린다 — 안 끝나도 훅이 매달리지 않게(죽였으니 남지 않는다)."""
    try:
        proc.kill()
    except (OSError, subprocess.SubprocessError, ValueError):
        pass
    try:
        proc.communicate(timeout=DROP_WAIT)
    except (OSError, subprocess.SubprocessError, ValueError):
        pass  # TimeoutExpired 포함 — 더 기다리지 않고 넘어간다


def git_status(repo: str, watch: list[str]) -> list[str]:
    """`git status --porcelain` 한 번으로 저장소 전체에서 바뀐 경로(추적 안 하는 파일 포함)를 낸다.

    경로를 좁히지 않는다 — 화면 폴더만 보던 때는 셸로 고친 `.claude/` · `tools/` · `tests/` 가 커밋 전까지
    빠졌다(2026-12-13). 메인 저장소에서 0.10초 안팎(좁힌 판 0.08초)이라 큰 일 카드 창에서만 부르는 지금 그대로 둔다.
    `watch` 는 전체 안에 들므로 명령에 넣지 않고, 같은 저장소 결과를 나눠 쓰는 열쇠(`status_cache`)로만 쓴다.
    """
    begun = _PREFETCH.pop(repo, None)
    try:
        if begun is None:
            begun = _spawn_status(repo)
        proc, started = begun
        try:
            stdout, _ = proc.communicate(timeout=max(0.1, GIT_TIMEOUT - (time.monotonic() - started)))
        except subprocess.TimeoutExpired:
            _kill_and_reap(proc)  # 시간 제한 없이 거두기를 기다리면 훅이 그대로 매달린다
            return StatusFailed()
    except (OSError, subprocess.SubprocessError):
        return StatusFailed()
    if proc.returncode != 0:
        return StatusFailed()
    out: list[str] = []
    parts = stdout.decode("utf-8", "replace").split("\0")
    i = 0
    while i < len(parts):
        entry = parts[i]
        i += 1
        if len(entry) < 4:
            continue
        out.append(entry[3:])
        if entry[0] in "RC":
            i += 1  # -z 에서 옮긴 줄은 옛 경로가 다음 칸에 온다
    return out
