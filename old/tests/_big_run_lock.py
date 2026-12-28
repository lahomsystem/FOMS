"""Queue big pytest runs (2+ xdist workers) so only one runs at a time on this machine.

Specs: docs/specs/2026-11-07-test-run-speed_SPEC.md §2.1 (why a queue),
docs/specs/2026-12-22-push-faster_SPEC.md §2.3 (pushes first),
docs/specs/2026-12-23-push-faster-2_SPEC.md §3.2 (first come first served, one push = one turn),
docs/specs/2026-12-23-tests-yield_SPEC.md §2.1 (tests give way to the windows).

Why: several Claude / Codex / Cursor windows share one Windows PC. When two full
suites overlap, each takes about 5 times longer (measured 230 s alone vs 1,257 s
overlapped). The xdist workers (about 1 GB each) also run the commit charge out,
and runs die with MemoryError. pytest itself holds a named mutex, so every
session and every tool gets the same rule without remembering it.

- Windows only. CI (Linux) does nothing.
- Only the xdist master with numprocesses >= 2 takes the lock. Single-process
  runs of a few files never wait.
- Tests run below normal priority: a push or a big run one step down, a small
  run by hand at the lowest one. So the CPU goes to the screen and the commands
  of every window first, then to the queued run, then to small runs. Workers,
  browsers and servers inherit it.
- There are two lines, one for pushes (PUSH_SIGN) and one for everything else
  (LINE). Only the head of each line stands at the turn itself. Windows hands a
  mutex to whoever has waited longest, and a run waits in one go instead of
  queueing again every 30 seconds, so nobody loses the place.
- Pushes go first. The head of the other line always hands its turn over while a
  push waits, however long that takes. A run that has started is never interrupted.
- deploy_push.py takes the turn itself and keeps it until the push is done. The
  pytest runs inside it get FOMS_PYTEST_NO_LOCK=1.
- If the holder dies, Windows marks the mutex abandoned and the next run takes
  it at once, so no stale lock can remain.
- After JOIN_AFTER_S the run at the head of the lines starts next to the running
  one when enough memory is free; the next one looks JOIN_GAP_S later. After MAX_WAIT_S it starts anyway: the run in front is taken for hung.
- FOMS_PYTEST_NO_LOCK=1 turns the queue off.
"""
from __future__ import annotations

import json
import os
import sys
import threading
import time
from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from typing import Any

MUTEX_NAME = "Local\\FOMS_PYTEST_BIG_RUN"
PUSH_SIGN_NAME = "Local\\FOMS_PYTEST_PUSH_WAITING"
LINE_NAME = "Local\\FOMS_PYTEST_OTHER_LINE"
PUSH_RUN_ENV = "FOMS_PYTEST_PUSH_RUN"
NO_LOCK_ENV = "FOMS_PYTEST_NO_LOCK"
INFO_FILE = os.path.join(os.environ.get("TEMP") or os.environ.get("TMP") or ".", "foms_pytest_big_run.json")
SAY_EVERY_S = 30.0
JOIN_AFTER_S = 30 * 60
MAX_WAIT_S = 60 * 60
JOIN_GAP_S = 120.0  # a run that just joined needs this long before its memory shows
GIVE_WAY_PAUSE_S = 1.0  # long enough for the waiting push to pick up the turn
PICKED_RUN_GB = 8.0
WHOLE_RUN_GB = 13.0

_WAIT_OBJECT_0 = 0x00000000
_WAIT_ABANDONED = 0x00000080
_WAIT_TIMEOUT = 0x00000102
_INFINITE = 0xFFFFFFFF
_BELOW_NORMAL = 0x00004000
_IDLE = 0x00000040  # the lowest priority class

_state: dict[str, Any] = {}


def should_lock(platform: str, is_worker: bool, numprocesses: Any, env: Mapping[str, str]) -> bool:
    """Decide whether this pytest process must queue (pure function, unit tested)."""
    if platform != "win32" or is_worker:
        return False
    if env.get(NO_LOCK_ENV) == "1":
        return False
    return _is_big(numprocesses)


def _is_big(numprocesses: Any) -> bool:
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
    try:
        print(line, file=sys.__stderr__, flush=True)
    except Exception:  # whoever read our output is gone; the queue must go on
        pass


def _holder() -> str:
    try:
        with open(INFO_FILE, encoding="utf-8") as fh:
            info = json.load(fh)
        return f"PID {info.get('pid')} · {info.get('cwd')} · {info.get('started')} 시작" + (" · 푸시" if info.get("push") else "")
    except Exception:
        return "누구인지 모름"


def _kernel32() -> Any:
    import ctypes
    from ctypes import wintypes

    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateMutexW.restype = k32.CreateEventW.restype = k32.GetCurrentProcess.restype = wintypes.HANDLE
    k32.CreateMutexW.argtypes = (wintypes.LPVOID, wintypes.BOOL, wintypes.LPCWSTR)
    k32.CreateEventW.argtypes = (wintypes.LPVOID, wintypes.BOOL, wintypes.BOOL, wintypes.LPCWSTR)
    k32.SetPriorityClass.argtypes = (wintypes.HANDLE, wintypes.DWORD)
    k32.GetPriorityClass.restype = wintypes.DWORD
    for name in ("SetEvent", "ReleaseMutex", "CloseHandle", "GetPriorityClass"):
        getattr(k32, name).argtypes = (wintypes.HANDLE,)
    return k32


class Bell(threading.Event):
    """An event that also wakes a thread standing in Mutex.wait."""

    def __init__(self) -> None:
        super().__init__()
        self._k32 = _kernel32()
        self.handle = self._k32.CreateEventW(None, True, False, None)
        if not self.handle:
            raise OSError("CreateEventW failed")

    def set(self) -> None:
        super().set()
        self._k32.SetEvent(self.handle)

    def close(self) -> None:
        self._k32.CloseHandle(self.handle)


class Mutex:
    """A named Windows mutex. Only the thread that got it can release it."""

    def __init__(self, name: str) -> None:
        self._k32 = _kernel32()
        self._handle = self._k32.CreateMutexW(None, False, name)
        if not self._handle:
            raise OSError(f"CreateMutexW failed for {name}")

    def wait(self, bell: Any = None) -> bool:
        """True = it is ours now, also when its holder died. Without a bell: look once. With one: stand until it rings.

        _winapi.WaitForMultipleObjects also wakes on Ctrl+C in the main thread; a plain WaitForSingleObject does not.
        """
        import _winapi

        handles = [self._handle] if bell is None else [self._handle, bell.handle]
        code = _winapi.WaitForMultipleObjects(handles, False, 0 if bell is None else _INFINITE)
        if code in (_WAIT_OBJECT_0, _WAIT_ABANDONED):
            return True
        if code in (_WAIT_OBJECT_0 + 1, _WAIT_TIMEOUT):
            return False
        raise OSError(f"WaitForMultipleObjects returned {code:#x}")

    def release(self) -> None:
        self._k32.ReleaseMutex(self._handle)

    def close(self) -> None:
        self._k32.CloseHandle(self._handle)


def free_gb() -> float:
    """Memory a new run can still take: the smaller of free RAM and what is left of the commit limit."""
    import ctypes

    class Status(ctypes.Structure):
        _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [
            (name, ctypes.c_ulonglong)
            for name in ("total_ram", "free_ram", "commit_limit", "commit_left", "total_virtual", "free_virtual", "extended")
        ]

    status = Status()
    status.length = ctypes.sizeof(Status)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
        return 0.0
    return min(status.free_ram, status.commit_left) / 1024**3


class Patience:
    """Tells the user every SAY_EVERY_S whom we wait for, and rings the bell when it is time to stop waiting."""

    def __init__(self, bell: Any, say: Callable[[str], None], need_gb: float) -> None:
        self.bell, self.say, self.need_gb = bell, say, need_gb
        self.started = time.monotonic()
        self.why = ""
        self.had_to_wait = False
        self._head_since: float | None = None
        self._push_waits: Callable[[], bool] = lambda: False
        self._done = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True, name="foms-queue-patience")

    def waited(self) -> int:
        return int(time.monotonic() - self.started)

    def stand(self, mutex: Any, why: str) -> bool:
        """Wait for `mutex` in one go. False = the bell rang, so go ahead without it."""
        if self.bell.is_set():
            return False
        if mutex.wait():
            return True
        self.why = why
        self.tell()
        self.start_clock()
        return mutex.wait(self.bell)

    def start_clock(self) -> None:
        if not self.had_to_wait:
            self.had_to_wait = True
            self._thread.start()

    def tell(self) -> None:
        self.say(f"{self.why} — {_holder()} (기다린 시간 {self.waited()}초)")

    def at_head(self, push_waits: Callable[[], bool]) -> None:
        """This run is next for the turn. Only such a run may join, so that waiting runs do not all start at once."""
        self._push_waits = push_waits
        self._head_since = time.monotonic()

    def _may_join(self) -> bool:
        if self._head_since is None or self.waited() < JOIN_AFTER_S:
            return False
        if self._push_waits():
            self._head_since = time.monotonic()
            return False
        return time.monotonic() - self._head_since >= JOIN_GAP_S and free_gb() >= self.need_gb

    def _run(self) -> None:
        try:
            self._watch()
        except Exception:
            self.bell.set()  # nobody else keeps the time limit

    def _watch(self) -> None:
        while not self._done.wait(SAY_EVERY_S):
            minutes = self.waited() // 60
            if self.waited() >= MAX_WAIT_S:
                self.say(f"{minutes}분을 기다렸지만 앞 시험({_holder()})이 안 끝나 기다리지 않고 시작합니다.")
            elif self._may_join():
                self.say(f"{minutes}분을 기다렸고 메모리가 넉넉해 앞 시험({_holder()})과 함께 시작합니다.")
            else:
                self.tell()
                continue
            self.bell.set()
            return

    def close(self) -> None:
        self._done.set()
        if self._thread.ident is not None:
            self._thread.join()


def take_turn(turn: Any, sign: Any, line: Any, push: bool, patience: Patience) -> bool:
    """Queue until `turn` is ours. False = waited long enough, so go ahead without it.

    A push holds `sign` while it waits and any other run holds `line`, so each kind goes in the order it came.
    """
    another_run = "다른 창의 큰 시험이 끝나기를 기다립니다"
    mine = sign if push else line
    if not patience.stand(mine, "먼저 온 푸시 뒤에서 기다립니다. 지금 도는 시험" if push else "먼저 온 시험 뒤에서 기다립니다. 지금 도는 시험"):
        return False
    try:
        patience.at_head(lambda: not push and _is_held(sign))
        ours = patience.stand(turn, another_run)
        gave_way = False
        patience.why = another_run
        while ours and not push and _is_held(sign):
            turn.release()
            if not gave_way:
                patience.say("푸시가 기다리고 있어 먼저 보냅니다. 끝나면 이어서 시작합니다.")
            gave_way = True
            patience.start_clock()  # the turn may stay free while a push keeps its sign, so stand() alone never starts it
            time.sleep(GIVE_WAY_PAUSE_S)
            ours = patience.stand(turn, another_run)
    finally:
        mine.release()
    if ours and patience.had_to_wait:
        patience.say(f"차례가 왔습니다. {patience.waited()}초 기다린 뒤 시작합니다.")
    return ours


def _is_held(mutex: Any) -> bool:
    if not mutex.wait():
        return True
    mutex.release()
    return False


def acquire(config: Any = None, push: bool = False, need_gb: float = PICKED_RUN_GB) -> bool:
    """Wait for this run's turn. True = held (release later), False = proceeding without it."""
    opened: list[Any] = []
    ours = False
    try:
        for kind in (Bell, lambda: Mutex(MUTEX_NAME), lambda: Mutex(PUSH_SIGN_NAME), lambda: Mutex(LINE_NAME)):
            opened.append(kind())
        bell, turn, sign, line = opened
        patience = Patience(bell, lambda message: _say(config, message), need_gb)
        try:
            ours = take_turn(turn, sign, line, push, patience)
        finally:
            patience.close()  # before the bell's handle goes away
    except OSError:
        if len(opened) > 1:
            opened[1].release()  # it may already be ours; releasing one that is not does nothing
        ours = False
    finally:
        for handle in opened:
            if not (ours and handle is opened[1]):
                handle.close()
    if not ours:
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


@contextmanager
def push_turn(need_gb: float) -> Iterator[None]:
    """One turn for a whole push: from the picked tests until `git push` is done (deploy_push.py)."""
    if should_lock(sys.platform, False, "auto", os.environ):
        acquire(None, push=True, need_gb=need_gb)
    try:
        yield
    finally:
        release()


def step_back(to: int) -> None:
    """Lower this process to priority `to`, never raise it. What it starts later (workers, browsers, servers) inherits it."""
    k32 = _kernel32()
    me = k32.GetCurrentProcess()
    if k32.GetPriorityClass(me) not in (to, _IDLE):
        k32.SetPriorityClass(me, to)


def configure(config: Any) -> None:
    if hasattr(config, "workerinput"):
        return
    from tests import _whole_run_guard

    files = _whole_run_guard.check(config, os.environ)
    numprocesses = getattr(config.option, "numprocesses", 0)
    is_push = os.environ.get(PUSH_RUN_ENV) == "1"
    if sys.platform == "win32":
        step_back(_BELOW_NORMAL if is_push or _is_big(numprocesses) else _IDLE)
    if should_lock(sys.platform, False, numprocesses, os.environ):
        acquire(config, push=is_push, need_gb=WHOLE_RUN_GB if files > _whole_run_guard.MANY_FILES else PICKED_RUN_GB)


def unconfigure(config: Any) -> None:
    release()
