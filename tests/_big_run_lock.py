"""Queue big pytest runs (2+ xdist workers) so only one runs at a time on this machine.

Spec: docs/specs/2026-11-07-test-run-speed_SPEC.md §2.1. Pushes go first since 2026-12-22:
docs/specs/2026-12-22-push-faster_SPEC.md §2.3.

Why: several Claude / Codex / Cursor windows share one Windows PC. When two full
suites overlap, each takes about 5 times longer (measured 230 s alone vs 1,257 s
overlapped). The xdist workers (about 1 GB each) also run the commit charge out,
and runs die with MemoryError. pytest itself holds a named mutex, so every
session and every tool gets the same rule without remembering it.

- Windows only. CI (Linux) does nothing.
- Only the xdist master with numprocesses >= 2 takes the lock. Single-process
  runs of a few files never wait.
- If the holder dies, Windows marks the mutex abandoned and the next run takes
  it at once, so no stale lock can remain.
- After MAX_WAIT_S the run stops waiting, prints a warning and proceeds, so a
  hung run cannot block everyone forever.
- FOMS_PYTEST_NO_LOCK=1 turns it off.
- Pushes go first. pre_push_smoke sets FOMS_PYTEST_PUSH_RUN=1, and such a run holds
  a second mutex, the "a push is waiting" sign, until its turn comes. Any other run
  that gets its turn looks at the sign first. If a push holds it, the run hands the
  turn over and queues again. After GIVE_WAY_S it stops giving way, so a row of
  pushes cannot hold it back forever. A run that has started is never interrupted.
"""
from __future__ import annotations

import json
import os
import sys
import time
from collections.abc import Callable
from typing import Any, Mapping

MUTEX_NAME = "Local\\FOMS_PYTEST_BIG_RUN"
PUSH_SIGN_NAME = "Local\\FOMS_PYTEST_PUSH_WAITING"
PUSH_RUN_ENV = "FOMS_PYTEST_PUSH_RUN"
INFO_FILE = os.path.join(os.environ.get("TEMP") or os.environ.get("TMP") or ".", "foms_pytest_big_run.json")
WAIT_STEP_MS = 30_000
MAX_WAIT_S = 30 * 60
GIVE_WAY_S = 15 * 60
GIVE_WAY_PAUSE_S = 1.0  # long enough for the waiting push to pick up the turn

_WAIT_OBJECT_0 = 0x00000000
_WAIT_ABANDONED = 0x00000080
_WAIT_TIMEOUT = 0x00000102

_state: dict[str, Any] = {}


def should_lock(platform: str, is_worker: bool, numprocesses: Any, env: Mapping[str, str]) -> bool:
    """Decide whether this pytest process must queue (pure function, unit tested)."""
    if platform != "win32" or is_worker:
        return False
    if env.get("FOMS_PYTEST_NO_LOCK") == "1":
        return False
    if isinstance(numprocesses, str):
        return numprocesses in ("auto", "logical")
    try:
        return int(numprocesses or 0) >= 2
    except (TypeError, ValueError):
        return False


def _say(config: Any, message: str) -> None:
    """Print past pytest's output capture so a waiting user sees it at once."""
    line = f"[FOMS 줄 서기] {message}"
    capman = config.pluginmanager.getplugin("capturemanager") if config is not None else None
    try:
        if capman is not None:
            with capman.global_and_fixture_disabled():
                print(line, flush=True)
            return
    except Exception:
        pass
    print(line, file=sys.__stderr__, flush=True)


def _holder() -> str:
    try:
        with open(INFO_FILE, encoding="utf-8") as fh:
            info = json.load(fh)
        return f"PID {info.get('pid')} · {info.get('cwd')} · {info.get('started')} 시작" + (" · 푸시" if info.get("push") else "")
    except Exception:
        return "누구인지 모름"


class Mutex:
    """A named Windows mutex. Only the thread that got it can release it."""

    def __init__(self, name: str) -> None:
        import ctypes
        from ctypes import wintypes

        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.CreateMutexW.restype = wintypes.HANDLE
        k32.CreateMutexW.argtypes = (wintypes.LPVOID, wintypes.BOOL, wintypes.LPCWSTR)
        k32.WaitForSingleObject.restype = wintypes.DWORD
        k32.WaitForSingleObject.argtypes = (wintypes.HANDLE, wintypes.DWORD)
        k32.ReleaseMutex.argtypes = (wintypes.HANDLE,)
        k32.CloseHandle.argtypes = (wintypes.HANDLE,)
        self._k32 = k32
        self._handle = k32.CreateMutexW(None, False, name)
        if not self._handle:
            raise OSError(f"CreateMutexW failed for {name} ({ctypes.get_last_error()})")

    def wait(self, timeout_ms: int) -> bool:
        """True = it is ours now. A mutex whose holder died (abandoned) becomes ours as well."""
        code = self._k32.WaitForSingleObject(self._handle, timeout_ms)
        if code in (_WAIT_OBJECT_0, _WAIT_ABANDONED):
            return True
        if code == _WAIT_TIMEOUT:
            return False
        raise OSError(f"WaitForSingleObject returned {code:#x}")

    def release(self) -> None:
        self._k32.ReleaseMutex(self._handle)

    def close(self) -> None:
        self._k32.CloseHandle(self._handle)


def take_turn(turn: Any, sign: Any, push: bool, say: Callable[[str], None]) -> bool:
    """Queue until `turn` is ours. False = MAX_WAIT_S passed, so go ahead without it.

    A push holds `sign` while it waits. Any other run that finds `sign` held gives its turn away.
    """
    started = time.monotonic()
    had_to_wait = False

    def waited() -> int:
        return int(time.monotonic() - started)

    def wait_for(mutex: Any, why: str) -> bool:
        nonlocal had_to_wait
        step_ms = 0
        while not mutex.wait(step_ms):
            if waited() >= MAX_WAIT_S:
                say(f"{waited() // 60}분을 기다렸지만 앞 시험({_holder()})이 안 끝나 기다리지 않고 시작합니다.")
                return False
            say(f"{why} — {_holder()} (기다린 시간 {waited()}초)")
            had_to_wait, step_ms = True, WAIT_STEP_MS
        return True

    def push_is_waiting() -> bool:
        if not sign.wait(0):
            return True
        sign.release()
        return False

    another_run = "다른 창의 큰 시험이 끝나기를 기다립니다"
    if push:
        if not wait_for(sign, "먼저 온 푸시 뒤에서 기다립니다. 지금 도는 시험"):
            return False
        try:
            ours = wait_for(turn, another_run)
        finally:
            sign.release()
    else:
        gave_way = False
        while (ours := wait_for(turn, another_run)) and waited() < GIVE_WAY_S and push_is_waiting():
            turn.release()
            if not gave_way:
                say("푸시가 기다리고 있어 먼저 보냅니다. 끝나면 이어서 시작합니다.")
            gave_way = had_to_wait = True
            time.sleep(GIVE_WAY_PAUSE_S)
    if ours and had_to_wait:
        say(f"앞 시험이 끝났습니다. {waited()}초 기다린 뒤 시작합니다.")
    return ours


def acquire(config: Any = None, push: bool = False) -> bool:
    """Wait for this run's turn. True = held (release later), False = proceeding without it."""
    try:
        turn, sign = Mutex(MUTEX_NAME), Mutex(PUSH_SIGN_NAME)
    except OSError:
        return False
    try:
        ours = take_turn(turn, sign, push, lambda message: _say(config, message))
    except OSError:
        turn.release()  # it may already be ours; releasing one that is not does nothing
        ours = False
    sign.close()
    if not ours:
        turn.close()
        return False
    _state["turn"] = turn
    try:
        with open(INFO_FILE, "w", encoding="utf-8") as fh:
            json.dump(
                {"pid": os.getpid(), "cwd": os.getcwd(), "started": time.strftime("%H:%M:%S"), "push": push},
                fh,
                ensure_ascii=False,
            )
    except Exception:
        pass
    return True


def release() -> None:
    turn = _state.pop("turn", None)
    if turn is None:
        return
    try:
        with open(INFO_FILE, encoding="utf-8") as fh:
            mine = json.load(fh).get("pid") == os.getpid()
        if mine:
            os.remove(INFO_FILE)
    except Exception:
        pass
    turn.release()
    turn.close()


def configure(config: Any) -> None:
    is_worker = hasattr(config, "workerinput")
    numprocesses = getattr(config.option, "numprocesses", 0)
    if should_lock(sys.platform, is_worker, numprocesses, os.environ):
        acquire(config, push=os.environ.get(PUSH_RUN_ENV) == "1")


def unconfigure(config: Any) -> None:
    release()
