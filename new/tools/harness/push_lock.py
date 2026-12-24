"""deploy 올리기 줄 서기 — 한 PC 에서 "최신 받기 → 맞추기 → 올리기" 순간을 한 창씩만 한다.

설계서: docs/specs/2026-12-09-push-queue-lean-smoke_SPEC.md §1.

`tests/_big_run_lock.py` 와 같은 방식이다. Windows 이름 붙은 뮤텍스를 쓰므로 창(프로세스)이 죽으면
운영체제가 바로 풀어 준다(WAIT_ABANDONED = 잡은 것으로 본다). 잠금 이름은 저장소마다 다르다:
`Local\\FOMS_DEPLOY_PUSH_<git common dir 절대경로 소문자 sha1 앞 12자>` — 워크트리끼리는 같은 저장소라
같은 잠금을 쓴다.

- 잡은 쪽 정보(pid · cwd · 시작 시각)는 `<git common dir>/foms-deploy-push.json` 에 적고, 풀 때 지운다.
- `timeout_s` 가 지나도 못 잡으면 경고하고 잠금 없이 진행한다(`yield False`). git 이 겹친 올림을 스스로 거절한다.
- Windows 가 아니거나 `FOMS_PUSH_NO_LOCK=1` 이면 아무 일도 하지 않는다(`yield False`).

사용:
    with push_lock() as held:
        ...  # held 가 True 면 잠금을 쥐고 있다
"""
from __future__ import annotations

import contextlib
import hashlib
import json
import os
import subprocess
import sys
import time
from typing import Any, Callable, Iterator

INFO_NAME = "foms-deploy-push.json"
DEFAULT_TIMEOUT_S = 120
#: 기다리는 동안 누가 잡고 있는지 알리는 간격(밀리초).
WAIT_STEP_MS = 5_000

_WAIT_OBJECT_0 = 0x00000000
_WAIT_ABANDONED = 0x00000080
_WAIT_TIMEOUT = 0x00000102


def _git_common_dir(cwd: str) -> str | None:
    """`git rev-parse --git-common-dir` 의 절대 경로. 저장소가 아니거나 git 이 없으면 None."""
    try:
        proc = subprocess.run(
            ["git", "rev-parse", "--git-common-dir"],
            cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    out = (proc.stdout or "").strip()
    if proc.returncode != 0 or not out:
        return None
    return os.path.abspath(os.path.join(cwd, out))


def mutex_name(common_dir: str) -> str:
    """저장소별 뮤텍스 이름(절대경로를 소문자로 맞춘 sha1 앞 12자)."""
    key = os.path.abspath(common_dir).replace("\\", "/").lower()
    return "Local\\FOMS_DEPLOY_PUSH_" + hashlib.sha1(key.encode("utf-8")).hexdigest()[:12]


def _enabled(env: Any = None) -> bool:
    env = os.environ if env is None else env
    return sys.platform == "win32" and env.get("FOMS_PUSH_NO_LOCK") != "1"


def _say(message: str) -> None:
    print(f"[FOMS 올리기 줄 서기] {message}", file=sys.stderr, flush=True)


def _holder(info_path: str) -> str:
    try:
        with open(info_path, encoding="utf-8") as fh:
            info = json.load(fh)
        return f"PID {info.get('pid')} · {info.get('cwd')} · {info.get('started')} 시작"
    except Exception:  # noqa: BLE001 - 정보 파일이 없거나 깨졌으면 모른다고만 알린다
        return "누구인지 모름"


def _write_info(info_path: str) -> None:
    try:
        with open(info_path, "w", encoding="utf-8") as fh:
            json.dump(
                {"pid": os.getpid(), "cwd": os.getcwd(), "started": time.strftime("%H:%M:%S")},
                fh,
                ensure_ascii=False,
            )
    except OSError as exc:
        _say(f"잡은 쪽 정보를 적지 못했습니다({exc}). 잠금은 그대로 유지합니다.")


def _clear_info(info_path: str) -> None:
    try:
        with open(info_path, encoding="utf-8") as fh:
            mine = json.load(fh).get("pid") == os.getpid()
        if mine:
            os.remove(info_path)
    except FileNotFoundError:
        pass
    except Exception as exc:  # noqa: BLE001 - 지우지 못해도 다음 사람이 덮어쓴다
        _say(f"잡은 쪽 정보를 지우지 못했습니다({exc}).")


def _kernel32() -> Any:
    import ctypes
    from ctypes import wintypes

    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateMutexW.restype = wintypes.HANDLE
    k32.CreateMutexW.argtypes = (wintypes.LPVOID, wintypes.BOOL, wintypes.LPCWSTR)
    k32.WaitForSingleObject.restype = wintypes.DWORD
    k32.WaitForSingleObject.argtypes = (wintypes.HANDLE, wintypes.DWORD)
    k32.ReleaseMutex.argtypes = (wintypes.HANDLE,)
    k32.CloseHandle.argtypes = (wintypes.HANDLE,)
    return k32


def _acquire(k32: Any, name: str, info_path: str, timeout_s: float, say: Callable[[str], None]) -> Any:
    """뮤텍스를 잡고 핸들을 돌려준다. 못 잡으면(시간 초과 · 오류) None."""
    handle = k32.CreateMutexW(None, False, name)
    if not handle:
        say("잠금을 만들지 못해 줄을 서지 않고 진행합니다.")
        return None
    started = time.monotonic()
    announced = False
    while True:
        remaining_ms = max(0, int((timeout_s - (time.monotonic() - started)) * 1000))
        wait_ms = 0 if not announced else min(WAIT_STEP_MS, remaining_ms)
        rc = k32.WaitForSingleObject(handle, wait_ms)
        if rc in (_WAIT_OBJECT_0, _WAIT_ABANDONED):
            break
        if rc != _WAIT_TIMEOUT:
            k32.CloseHandle(handle)
            say("잠금을 기다리다 오류가 나 줄을 서지 않고 진행합니다.")
            return None
        waited = int(time.monotonic() - started)
        if time.monotonic() - started >= timeout_s:
            say(f"{waited}초를 기다렸지만 앞 창({_holder(info_path)})이 안 끝나 줄을 서지 않고 진행합니다.")
            k32.CloseHandle(handle)
            return None
        say(f"다른 창이 올리는 중입니다 — {_holder(info_path)} (기다린 시간 {waited}초)")
        announced = True
    if announced:
        say(f"앞 창이 끝났습니다. {int(time.monotonic() - started)}초 기다린 뒤 시작합니다.")
    return handle


@contextlib.contextmanager
def push_lock(
    timeout_s: float = DEFAULT_TIMEOUT_S,
    *,
    cwd: str | None = None,
    say: Callable[[str], None] | None = None,
) -> Iterator[bool]:
    """올리기 잠금을 잡는 컨텍스트 매니저. 잡았으면 True, 잠금 없이 진행하면 False 를 돌려준다.

    파라미터:
        timeout_s: 이만큼 기다려도 못 잡으면 경고하고 잠금 없이 진행한다.
        cwd: git 저장소로 쓸 폴더(기본: 현재 폴더).
        say: 안내 글을 내보낼 함수(기본: 표준 오류).
    """
    emit = say or _say
    if not _enabled():
        yield False
        return
    common = _git_common_dir(cwd or os.getcwd())
    if common is None:
        emit("git 저장소를 찾지 못해 줄을 서지 않고 진행합니다.")
        yield False
        return
    info_path = os.path.join(common, INFO_NAME)
    try:
        k32 = _kernel32()
    except (OSError, AttributeError) as exc:
        emit(f"잠금 도구를 불러오지 못해 줄을 서지 않고 진행합니다({exc}).")
        yield False
        return
    handle = _acquire(k32, mutex_name(common), info_path, timeout_s, emit)
    if handle is None:
        yield False
        return
    _write_info(info_path)
    try:
        yield True
    finally:
        _clear_info(info_path)
        k32.ReleaseMutex(handle)
        k32.CloseHandle(handle)
