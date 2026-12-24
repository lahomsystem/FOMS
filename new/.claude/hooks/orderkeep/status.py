"""`git status` 부르기(edits_bash.py 에서 나눔 — 500줄 넘지 않게, 12-14).

셸 명령 앞뒤 훅이 저장소 전체에서 바뀐 경로를 잰다. 훅 걸린 시간을 줄이려고 `prefetch_status` 로 먼저 띄워 두고
그동안 장부 감시 같은 다른 일을 한 뒤 `git_status` 가 결과를 받는다. 명령 · 폴더 · 결과 읽기는 바로 부를 때와 같다.
`edits_bash` 가 이 이름들을 그대로 다시 내보낸다(시험은 `edits_bash.git_status` 를 바꿔 끼운다).
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import time
from pathlib import Path
from typing import Any

try:  # 내장 sha1 — hashlib 은 OpenSSL DLL 을 올린다(`tools/harness/sha_builtin.py`). status_bg 는 그 폴더 없이 불러온다
    from _sha1 import sha1
except ImportError:  # pragma: no cover
    from hashlib import sha1

GIT_TIMEOUT = 10
DROP_WAIT = 0.2  # 쓰지 않은 미리 띄운 git 을 죽인 뒤 거두기를 기다리는 상한(초)


class StatusFailed(list):
    """`git status` 를 못 부른 빈 결과. 바뀐 것 없는 저장소(그냥 빈 목록)와 가른다(`edits_shell.baseline`)."""


#: 미리 띄워 둔 `git status`(저장소 → (프로세스, 띄운 때)). 훅 한 번 안에서만 산다 — 쓰지 않은 것은 `drop_prefetch` 가 거둔다.
_PREFETCH: dict[str, tuple[subprocess.Popen, float]] = {}
#: 띄우기 바로 앞의 시각(ns). 앞 훅은 이 값을 `t0_ns` 로 적는다 — git status 앞이라는 뜻은 그대로다.
_T0: dict[str, int] = {}
_STATUS_CMD = ("git", "status", "--porcelain", "-z", "--untracked-files=all")
_SAFE_RE = re.compile(r"[^A-Za-z0-9_.-]")

# ---- 뒤 훅의 git 을 훅 밖으로(12-17 훅 빠르게 넷째, 본문 `edits_defer.py`). 훅 프로세스 입구만 켠다
#: 이 값이 "1" 이면 뒤 훅은 git status 를 떨어진 프로세스에 맡기고, 앞 훅은 앞선 결과(캐시)를 앞 상태로 쓴다.
#: `guard_shell.py` · `post_bash.py` · `order_hook.py` 를 명령줄로 띄울 때 켠다 — 시험이 장치를 바로 부르면 예전 길이다.
DEFER_ENV = "FOMS_ORDER_DEFER"
POST_DIR = "bash_post"  # 창 폴더 아래 뒤 기록(`<tool_use_id>.json`) · 떨어진 git 결과(`.out`) 자리
CACHE_NAME = "status_cache.json"  # 창 폴더의 저장소별 마지막 git status 결과
CACHE_MAX_AGE_NS = 3600 * 1_000_000_000  # 이보다 오래된 캐시는 앞 상태로 쓰지 않는다(예전 길)
TOUCH_DIR = "repo_touch"  # `<tasks>/_log/repo_touch/<저장소 열쇠>.stamp` — 고친 시각이 캐시보다 늦으면 캐시를 안 쓴다


def defer_on() -> bool:
    return os.environ.get(DEFER_ENV) == "1"


LOCK_STALE_SECONDS = 60  # 쥐기 표시(`.lock`)가 이보다 오래되면 쥔 훅이 죽은 것으로 보고 치운다


def claim_rename(src: Path, dst: Path) -> bool:
    """`src` 를 `dst` 로 이름을 바꿔 쥔다. 둘이 같은 순간 쥐어도 한쪽만 이긴다.

    Windows 는 이름 바꾸기를 파일 핸들로 한다. 두 프로세스가 같은 순간 바꾸면 늦은 쪽도 이미 옮겨진 같은 파일을 같은
    이름으로 또 '바꾸고' 성공한다(`os.replace` · `os.rename` 둘 다, 실측 15번에 6~9번). 그래서 `<dst>.lock` 을
    `O_EXCL` 로 먼저 만든 쪽만 바꾸고, 바꾼 뒤 바로 표시를 지운다. 늦게 온 쪽은 원본이 이미 없어 진다."""
    lock = dst.with_name(dst.name + ".lock")
    try:
        os.close(os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
    except FileExistsError:
        try:  # 표시를 남기고 죽은 훅 — 오래된 표시만 치우고 이번에는 진다(다음 합류가 쥔다)
            if time.time() - lock.stat().st_mtime > LOCK_STALE_SECONDS:
                lock.unlink()
        except OSError:
            pass
        return False
    except OSError:
        return False
    try:
        os.replace(src, dst)
        return True
    except OSError:
        return False
    finally:
        try:
            lock.unlink()
        except OSError:
            pass


def has_pending(session: Path) -> bool:
    """이 창에 아직 합류하지 않은 뒤 기록이 있나(쥔 것 포함)."""
    try:
        return any(n.endswith((".json", ".claim")) for n in os.listdir(session / POST_DIR))
    except OSError:
        return False


def cache_entry(session: Path, repo: str | None) -> dict | None:
    """`repo` 의 쓸 만한 캐시(성공한 결과 · 한 시간 안 · 잰 뒤에 훅 안에서 고친 일이 없음). 없으면 None."""
    got = _read_dict(session / CACHE_NAME) if repo else None
    entry = got.get(repo) if got and repo else None
    if not isinstance(entry, dict) or entry.get("ok") is not True or not isinstance(entry.get("t_ns"), int) \
            or not isinstance(entry.get("paths"), list) or time.time_ns() - entry["t_ns"] > CACHE_MAX_AGE_NS:
        return None
    try:
        if _touch_path(session, str(repo)).stat().st_mtime_ns >= entry["t_ns"]:
            return None  # 캐시를 잰 뒤 Edit · Write(어느 창이든) 나 다른 창의 셸 쓰기 명령이 이 저장소를 고쳤다
    except OSError:
        pass
    return entry


def _touch_path(session: Path, repo: str) -> Path:
    """저장소마다 하나인 '고친 때' 표시 파일(모든 창이 같이 본다). `session` 은 `<tasks>/_sessions/<창>`."""
    key = sha1(os.path.normcase(os.path.abspath(repo)).encode("utf-8")).hexdigest()[:16]
    return session.parents[1] / "_log" / TOUCH_DIR / f"{key}.stamp"


def touch_repo(session: Path, repo: str | Path | None, back_ns: int = 0) -> None:
    """`repo` 를 지금 고쳤다고 표시한다 — 그 전에 잰 캐시는 어느 창 것이든 앞 상태로 쓰지 않는다(12-17 검토 A).

    캐시를 잰 뒤 Edit 로 고친 파일은 캐시에 없어서, 그 파일을 셸로 지우거나 되돌리면 앞뒤 어디에도 없어
    `shell` 줄이 빠졌다. 표시를 못 남기면 이 창 캐시라도 지운다. 시계는 한 칸이 수 ms 라 캐시와 같은 시각이면 캐시를
    안 쓴다 — 이 뒤에 잴 결과를 살리려는 쪽(뒤 훅)은 `back_ns` 만큼 앞당겨 적는다."""
    if not repo:
        return
    try:
        path = _touch_path(session, str(repo))
        path.parent.mkdir(parents=True, exist_ok=True)
        now = time.time_ns() - back_ns
        path.touch()
        os.utime(path, ns=(now, now))
    except OSError:
        try:
            (session / CACHE_NAME).unlink()
        except OSError:
            pass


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
    t0 = time.time_ns()
    try:
        _PREFETCH[repo] = _spawn_status(repo)
        _T0[repo] = t0
    except (OSError, subprocess.SubprocessError):
        pass


def prefetch_t0(repo: str | None) -> int | None:
    """`repo` 의 미리 띄운 git status 가 떠 있으면 띄우기 바로 앞 시각(ns), 아니면 None."""
    return _T0.get(repo) if repo and repo in _PREFETCH else None


def pre_name(tool_use_id: Any) -> str:
    """앞 기록 파일 이름(`bash_pre/<이름>`). `edits_bash.pre_path` 와 아래 `early_prefetch` 가 같이 쓴다."""
    return _SAFE_RE.sub("_", str(tool_use_id)) + ".json"


def folder_key(command: str, cwd: str | None, project: str) -> str:
    """명령이 도는 폴더 글자(`roots.json` 의 열쇠). git 을 부르지 않는다."""
    from effective_repo import native_path
    from guard_policy import first_cd_dir, git_command_dir
    from record_git_commit_ledger import recorded_git_actions

    actions = recorded_git_actions(command)
    raw = git_command_dir(command, actions[0]) if actions else first_cd_dir(command)
    base = native_path(cwd or project)
    target = base if raw is None else native_path(raw)
    if not os.path.isabs(target):
        target = os.path.join(base, target)
    return os.path.normcase(os.path.normpath(target))


def _read_dict(path: Path) -> dict | None:
    try:
        got = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return got if isinstance(got, dict) else None


def early_prefetch(name: str, payload: dict[str, Any], session: Path, project: str | None) -> None:
    """훅이 막 시작했을 때(판정 · 무거운 불러오기 앞) git status 를 띄운다(12-14 훅 빠르게).

    뒤에 `edits_bash` 가 같은 저장소를 부르면 이것을 받아 쓰고, 안 쓰면 `order_hook.run` 끝에서 거둔다.
    띄우는 저장소는 `edits_bash` 가 찾을 것과 같다 — 앞(`bash_pre`)은 `roots.json` 에 이미 찾아 둔 뿌리만,
    뒤(`bash_post`)는 같은 `tool_use_id` 의 앞 기록에 적힌 뿌리만 쓴다. 카드가 없는 창은 띄우지 않는다.
    `command` 는 앞에서 폴더를 찾을 때만 쓴다.
    """
    if not (session / "card").is_file():
        return
    command = str((payload.get("tool_input") or {}).get("command") or "")
    if name == "bash_pre":
        if project is None:
            return
        known = _read_dict(session / "roots.json")
        repo = known.get(folder_key(command, payload.get("cwd"), project)) if known else None
        if defer_on() and (has_pending(session) or cache_entry(session, repo if isinstance(repo, str) else None)):
            return  # 합류한 뒤 캐시를 앞 상태로 쓴다 — git 을 띄우지 않는다
    elif name == "bash_post":
        resp = payload.get("tool_response")
        if defer_on() and not (isinstance(resp, dict) and resp.get("backgroundTaskId")):
            return  # 끝난 명령의 git 은 떨어진 프로세스가 맡는다(`edits_defer.hand_off`)
        # 명령에 git 이 들면 커밋 장부 · 커밋 옮기기가 먼저 돈다. 둘이 쓰는 파일(`session_commit_ledger.json` ·
        # `tasks/` 아래)은 git 이 안 보는 파일이라, 그 앞에 띄워도 git status 결과는 같다
        tid = payload.get("tool_use_id")
        if not tid:
            return
        rec = _read_dict(session / "bash_pre" / pre_name(tid))
        repo = rec.get("repo") if rec else None
    else:
        return
    prefetch_status(repo if isinstance(repo, str) else None)


def drop_prefetch() -> None:
    """받아 가지 않은 미리 띄운 `git status` 를 끝내고 거둔다.

    죽이기(`kill`)는 늘 하고, 거두기는 `DROP_WAIT` 초까지만 기다린다 — 죽인 프로세스가 바로 안 끝나도 훅이 그것을
    기다리느라 늦어지지 않게 한다(죽였으니 남아 돌지 않는다)."""
    while _PREFETCH:
        repo, (proc, _started) = _PREFETCH.popitem()
        _T0.pop(repo, None)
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
    _T0.pop(repo, None)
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
    return parse_status(stdout)


def parse_status(stdout: bytes) -> list[str]:
    """`git status --porcelain -z` 출력에서 경로만 낸다(떨어진 git `status_bg.py` 도 같이 쓴다)."""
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
