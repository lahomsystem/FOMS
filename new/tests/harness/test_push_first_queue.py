"""큰 시험 줄에서 푸시가 먼저 가는지(tests/_big_run_lock.py) — 설계서 docs/specs/2026-12-22-push-faster_SPEC.md §2.3,
온 차례대로 가는지 · 얼마나 기다리는지는 docs/specs/2026-12-23-push-faster-2_SPEC.md §3.2.

순서 시험은 가짜 뮤텍스로 어디서나(리눅스 CI 포함) 돌고, Windows 에서는 진짜 뮤텍스로도 한 번 더 돈다.
진짜 뮤텍스는 시험마다 새 이름을 쓴다. 지금 이 PC 에서 실제로 도는 줄은 건드리지 않는다.
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import threading
import time
import types
import uuid
from contextlib import contextmanager
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
QUEUE_FILE = ROOT / "tests/_big_run_lock.py"
WINDOWS = sys.platform == "win32"
SOON = 10  # 이 안에 끝나야 하는 초. 붐비는 PC 에서도 넉넉하다
NORMAL, BELOW, IDLE = 0x20, 0x4000, 0x40  # 윈도우의 CPU 순위: 보통 · 한 칸 아래 · 가장 낮음


class FakeBell(threading.Event):
    """울리면 이 종을 들고 서 있는 뮤텍스도 깨운다."""

    def __init__(self) -> None:
        super().__init__()
        self.standing: list[threading.Condition] = []

    def set(self) -> None:
        super().set()
        for cond in list(self.standing):
            with cond:
                cond.notify_all()

    def close(self) -> None:
        pass


class FakeMutex:
    """한 프로세스 안에서 도는 뮤텍스. Windows 처럼 먼저 온 쪽에 넘긴다."""

    def __init__(self) -> None:
        self._cond, self._held, self._line = threading.Condition(), False, []

    def wait(self, bell=None) -> bool:
        me = object()
        with self._cond:
            if bell is None:
                if self._held or self._line:
                    return False
                self._held = True
                return True
            self._line.append(me)
            bell.standing.append(self._cond)
            self._cond.wait_for(lambda: bell.is_set() or (not self._held and self._line[0] is me))
            bell.standing.remove(self._cond)
            self._line.remove(me)
            got = not self._held and not bell.is_set()
            self._held = self._held or got
            self._cond.notify_all()
            return got

    def release(self) -> None:
        with self._cond:
            self._held = False
            self._cond.notify_all()


@pytest.fixture
def queue(tmp_path, monkeypatch):
    """줄 서기 모듈을 따로 한 벌 부른다 — 이 시험을 돌리는 pytest 가 쓰는 것과 섞이지 않게."""
    spec = importlib.util.spec_from_file_location("big_run_lock_under_test", QUEUE_FILE)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.MUTEX_NAME = f"Local\\FOMS_TEST_TURN_{uuid.uuid4().hex}"
    mod.PUSH_SIGN_NAME = f"Local\\FOMS_TEST_SIGN_{uuid.uuid4().hex}"
    mod.LINE_NAME = f"Local\\FOMS_TEST_LINE_{uuid.uuid4().hex}"
    mod.INFO_FILE = str(tmp_path / "holder.json")
    mod.SAY_EVERY_S = 0.05
    mod.GIVE_WAY_PAUSE_S = 0.02
    mod.JOIN_GAP_S = 0.1
    monkeypatch.delenv(mod.PUSH_RUN_ENV, raising=False)
    monkeypatch.delenv("FOMS_PYTEST_NO_LOCK", raising=False)
    return mod


@pytest.fixture(params=["fake", pytest.param("real", marks=pytest.mark.skipif(not WINDOWS, reason="Windows 뮤텍스"))])
def pair(request, queue):
    """(차례, 푸시가 기다린다는 표, 푸시가 아닌 시험의 줄)"""
    if request.param == "fake":
        queue.Bell = FakeBell
        return FakeMutex(), FakeMutex(), FakeMutex()
    return tuple(queue.Mutex(name) for name in (queue.MUTEX_NAME, queue.PUSH_SIGN_NAME, queue.LINE_NAME))


@contextmanager
def held(mutex, up_to: float = SOON):
    """다른 창(스레드)이 mutex 를 쥐고 있는 동안. 진짜 뮤텍스는 쥔 스레드가 놓아야 한다."""
    got, let_go = threading.Event(), threading.Event()

    def hold() -> None:
        assert mutex.wait()
        got.set()
        let_go.wait(up_to)
        mutex.release()

    thread = threading.Thread(target=hold, daemon=True)
    thread.start()
    assert got.wait(SOON)
    try:
        yield let_go.set
    finally:
        let_go.set()
        thread.join(SOON)


class Window(threading.Thread):
    """줄을 서는 창 하나. 차례가 오면 order 에 이름을 적고 바로 놓는다."""

    def __init__(self, queue, pair, name: str, *, push: bool, order: list[str]) -> None:
        super().__init__(daemon=True, name=name)
        self.queue, self.pair, self.push, self.order = queue, pair, push, order
        self.said: list[str] = []
        self.spoke = threading.Event()
        self.got: bool | None = None

    def run(self) -> None:
        bell = self.queue.Bell()
        patience = self.queue.Patience(bell, self._say, need_gb=8)
        self.got = self.queue.take_turn(*self.pair, self.push, patience)
        if self.got:
            self.order.append(self.name)
            self.pair[0].release()
        patience.close()
        bell.close()

    def _say(self, message: str) -> None:
        self.said.append(message)
        self.spoke.set()

    def start_and_wait_in_line(self) -> Window:
        self.start()
        assert self.spoke.wait(SOON), f"{self.name} 이 기다리지 않았다"
        return self

    def finish(self) -> str:
        self.join(SOON)
        assert not self.is_alive(), f"{self.name} 이 안 끝났다: {self.said[-3:]}"
        return "\n".join(self.said)


@pytest.mark.parametrize("push", [True, False], ids=["push", "other"])
def test_an_empty_line_starts_at_once_and_leaves_no_sign(queue, pair, push):
    order: list[str] = []
    window = Window(queue, pair, "w", push=push, order=order)
    window.start()
    assert window.finish() == ""  # 기다리지 않았으니 아무 말도 없다
    assert order == ["w"]
    with held(pair[0]), held(pair[1]), held(pair[2]):  # 차례도 표도 줄도 남에게 비어 있다
        pass


def test_a_push_goes_before_a_run_that_came_earlier(queue, pair):
    order: list[str] = []
    with held(pair[0]) as finish_running_one:
        other = Window(queue, pair, "other", push=False, order=order).start_and_wait_in_line()
        push = Window(queue, pair, "push", push=True, order=order).start_and_wait_in_line()
        finish_running_one()
        said = push.finish()
        other.finish()
    assert order == ["push", "other"]
    assert "다른 창의 큰 시험이 끝나기를 기다립니다" in said and "뒤 시작합니다" in said


def test_another_run_hands_its_turn_over_while_a_push_waits(queue, pair):
    order: list[str] = []
    with held(pair[1]) as push_got_its_turn:  # 푸시가 표를 쥐고 있다. 차례는 비어 있다
        other = Window(queue, pair, "other", push=False, order=order).start_and_wait_in_line()
        assert "푸시가 기다리고 있어 먼저 보냅니다" in other.said[0]
        assert order == []
        push_got_its_turn()
        said = other.finish()
    assert order == ["other"]
    assert said.count("먼저 보냅니다") == 1  # 비켜 줄 때마다 되풀이하지 않는다


def test_other_runs_go_in_the_order_they_came(queue, pair):
    """2026-12-23 전에는 30초마다 줄을 새로 서서, 늦게 온 창이 먼저 가는 일이 있었다."""
    order: list[str] = []
    with held(pair[0]) as finish_running_one:
        waiting = []
        for name in ("first", "second", "third"):
            waiting.append(Window(queue, pair, name, push=False, order=order).start_and_wait_in_line())
            time.sleep(0.5)  # 말을 한 뒤 줄에 서기까지
        assert "먼저 온 시험 뒤에서 기다립니다" in waiting[1].said[0]
        finish_running_one()
        for window in waiting:
            window.finish()
    assert order == ["first", "second", "third"]


def test_pushes_go_in_the_order_they_came(queue, pair):
    order: list[str] = []
    with held(pair[1]) as earlier_push_left:
        later = Window(queue, pair, "later push", push=True, order=order).start_and_wait_in_line()
        assert "먼저 온 푸시 뒤에서 기다립니다" in later.said[0]
        assert order == []
        earlier_push_left()
        later.finish()
    assert order == ["later push"]


@pytest.mark.parametrize("push, busy", [(True, 0), (True, 1), (False, 0), (False, 1), (False, 2)],
                         ids=["push-turn", "push-sign", "other-turn", "other-gives-way", "other-line"])
def test_the_time_limit_lets_a_run_go_ahead_and_leaves_no_sign(queue, pair, push, busy):
    queue.JOIN_AFTER_S = queue.MAX_WAIT_S = 0
    queue.free_gb = lambda: 0.0
    order: list[str] = []
    with held(pair[busy]):
        window = Window(queue, pair, "w", push=push, order=order)
        window.start()
        said = window.finish()
        assert (window.got, order) == (False, [])
        assert "기다리지 않고 시작합니다" in said
    with held(pair[0]), held(pair[1]), held(pair[2]):  # 포기한 창이 아무것도 쥐고 있지 않다
        pass


@pytest.mark.parametrize("free, joins", [(8.0, True), (7.9, False)])
def test_after_half_an_hour_a_run_joins_only_when_memory_is_free(queue, pair, free, joins):
    queue.JOIN_AFTER_S = 0
    queue.free_gb = lambda: free
    order: list[str] = []
    with held(pair[0]) as finish_running_one:
        window = Window(queue, pair, "w", push=False, order=order)
        window.start()
        if not joins:
            window.join(0.5)
            assert window.is_alive()  # 메모리가 모자라면 계속 기다린다
            finish_running_one()
        said = window.finish()
    assert window.got is not joins
    assert ("메모리가 넉넉해" in said) is joins


@pytest.mark.parametrize("pushes", [(False, False, False), (True, True, True), (False, True)],
                         ids=["others", "pushes", "one-of-each"])
def test_waiting_runs_join_one_at_a_time(queue, pair, pushes):
    """30분을 넘긴 창이 여럿이어도 한꺼번에 시작하면 메모리가 모자란다."""
    queue.JOIN_AFTER_S, queue.JOIN_GAP_S = 0, 1.0
    queue.free_gb = lambda: 9.0
    order: list[str] = []
    began: list[float] = []
    ring = queue.Bell.set
    queue.Bell = type("CountingBell", (queue.Bell,), {"set": lambda self: (began.append(time.monotonic()), ring(self))[1]})
    with held(pair[0], up_to=60):
        windows = [Window(queue, pair, str(n), push=push, order=order).start_and_wait_in_line() for n, push in enumerate(pushes)]
        for window in windows:
            window.finish()
    assert len(began) == len(pushes)
    assert all(later - earlier >= 0.8 for earlier, later in zip(began, began[1:]))


def test_a_closed_output_does_not_stop_the_clock(queue, pair, monkeypatch):
    queue.MAX_WAIT_S = 0

    def closed(*_args, **_kw):
        raise OSError("출력을 받던 쪽이 닫혔다")

    monkeypatch.setattr(queue.sys, "__stderr__", types.SimpleNamespace(write=closed, flush=closed))
    window = Window(queue, pair, "w", push=False, order=[])
    window._say = lambda message: queue._say(None, message)
    with held(pair[0], up_to=60):
        window.start()
        window.finish()
    assert window.got is False


def test_limits_are_half_an_hour_and_an_hour(queue):
    assert (queue.JOIN_AFTER_S, queue.MAX_WAIT_S) == (30 * 60, 60 * 60)
    assert (queue.PICKED_RUN_GB, queue.WHOLE_RUN_GB) == (8.0, 13.0)


@pytest.mark.skipif(not WINDOWS, reason="Windows 메모리")
def test_free_memory_is_a_believable_number(queue):
    assert 0 < queue.free_gb() < 4096


# --- pytest 에 물린 곳 -----------------------------------------------------------------------
@pytest.mark.parametrize("env, push", [({"FOMS_PYTEST_PUSH_RUN": "1"}, True), ({}, False), ({"FOMS_PYTEST_PUSH_RUN": "0"}, False)])
def test_configure_tells_push_runs_apart(queue, monkeypatch, env, push):
    calls = []
    monkeypatch.setattr(queue, "acquire", lambda config, push, need_gb: calls.append((push, need_gb)))
    monkeypatch.setattr(queue, "should_lock", lambda *_args: True)
    monkeypatch.setattr(queue, "step_back", lambda to: None)  # 이 시험을 돌리는 pytest 의 순위를 바꾸지 않게
    monkeypatch.setattr("tests._whole_run_guard.check", lambda config, env: 700 + push)
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    queue.configure(types.SimpleNamespace(option=types.SimpleNamespace(numprocesses=8)))
    assert calls == [(push, queue.WHOLE_RUN_GB if push else queue.PICKED_RUN_GB)]  # 700개를 넘으면 큰 실행이다


@pytest.mark.parametrize("platform, workers, env, priority", [
    ("win32", 0, {}, [IDLE]), ("win32", 1, {}, [IDLE]), ("win32", 8, {}, [BELOW]), ("win32", "auto", {}, [BELOW]),
    ("win32", 0, {"FOMS_PYTEST_PUSH_RUN": "1"}, [BELOW]), ("win32", 8, {"FOMS_PYTEST_NO_LOCK": "1"}, [BELOW]), ("linux", 8, {}, []),
], ids=["one-process", "one-worker", "queued", "queued-auto", "push", "turn-already-ours", "ci"])
def test_tests_give_way_to_the_windows_and_small_ones_also_to_a_push(queue, monkeypatch, platform, workers, env, priority):
    calls = []
    monkeypatch.setattr(queue.sys, "platform", platform)
    monkeypatch.setattr(queue, "acquire", lambda *_args, **_kw: None)
    monkeypatch.setattr(queue, "step_back", calls.append)
    monkeypatch.setattr("tests._whole_run_guard.check", lambda config, env: 1)
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    queue.configure(types.SimpleNamespace(option=types.SimpleNamespace(numprocesses=workers)))
    assert calls == priority


@pytest.mark.parametrize("now, to, after", [
    (NORMAL, BELOW, BELOW), (NORMAL, IDLE, IDLE), (BELOW, IDLE, IDLE), (BELOW, BELOW, BELOW), (IDLE, BELOW, IDLE), (IDLE, IDLE, IDLE),
])
def test_priority_only_goes_down(queue, monkeypatch, now, to, after):
    """낮은 순위로 켠 창에서 시험을 돌려도(`start /low`, `nice`) 도로 올리지 않는다."""
    at = [now]
    fake = types.SimpleNamespace(
        GetCurrentProcess=lambda: -1, GetPriorityClass=lambda _me: at[-1], SetPriorityClass=lambda _me, new: at.append(new),
    )
    monkeypatch.setattr(queue, "_kernel32", lambda: fake)
    queue.step_back(to)
    assert at[-1] == after


@pytest.mark.skipif(not WINDOWS, reason="Windows 순위")
@pytest.mark.parametrize("name, value", [("_BELOW_NORMAL", BELOW), ("_IDLE", IDLE)])
def test_what_a_run_starts_inherits_the_priority(name, value):
    """일꾼 · 브라우저 · 서버는 시험이 띄운다. 진짜 윈도우에서 물려받는지 본다."""
    show = "import ctypes; k = ctypes.WinDLL('kernel32'); k.GetCurrentProcess.restype = ctypes.c_void_p; " \
           "k.GetPriorityClass.argtypes = (ctypes.c_void_p,); print(k.GetPriorityClass(k.GetCurrentProcess()), flush=True)"
    code = f"import subprocess, sys; from tests import _big_run_lock as q; q.step_back(q.{name}); {show}; " \
           f"subprocess.run([sys.executable, '-c', {show!r}], check=True)"
    run = subprocess.run([sys.executable, "-c", code], cwd=QUEUE_FILE.parents[1], capture_output=True, text=True,
                         creationflags=subprocess.NORMAL_PRIORITY_CLASS)
    assert run.stdout.split() == [str(value)] * 2, run.stderr


@pytest.mark.skipif(not WINDOWS, reason="Windows 뮤텍스")
def test_one_push_turn_covers_everything_inside_it(queue, monkeypatch):
    turn = queue.Mutex(queue.MUTEX_NAME)

    def free() -> bool:
        got = []
        looker = threading.Thread(target=lambda: got.append(turn.wait() and (turn.release() or True)))
        looker.start()
        looker.join(SOON)
        return got[0]

    with pytest.raises(RuntimeError), queue.push_turn(8.0):
        assert not free()
        raise RuntimeError("시험이 깨졌다")
    assert free()
    monkeypatch.setenv(queue.NO_LOCK_ENV, "1")
    with queue.push_turn(8.0):
        assert free()


@pytest.mark.skipif(not WINDOWS, reason="Windows 뮤텍스")
def test_ctrl_c_wakes_a_waiting_window(queue):
    """기다리는 창에서 Ctrl+C 를 누르면 한 시간을 기다리지 않고 바로 끝난다."""
    turn = queue.Mutex(queue.MUTEX_NAME)
    with held(turn, up_to=120):  # 잠금이 먼저 풀려서 끝난 것을 Ctrl+C 로 착각하지 않게
        waiting = subprocess.Popen(
            [sys.executable, "-c", (
                "import importlib.util, signal, sys, threading\n"
                "spec = importlib.util.spec_from_file_location('q', sys.argv[1])\n"
                "q = importlib.util.module_from_spec(spec); spec.loader.exec_module(q)\n"
                "threading.Timer(1, lambda: signal.raise_signal(signal.SIGINT)).start()\n"
                "q.Mutex(sys.argv[2]).wait(q.Bell())\n"
            ), str(QUEUE_FILE), queue.MUTEX_NAME], stderr=subprocess.PIPE, text=True)
        try:
            _, err = waiting.communicate(timeout=60)
        finally:
            waiting.kill()
    assert "KeyboardInterrupt" in err


@pytest.mark.skipif(not WINDOWS, reason="Windows 뮤텍스")
def test_acquire_writes_who_runs_and_release_cleans_up(queue):
    assert queue.acquire(None, push=True) is True
    info = json.loads(Path(queue.INFO_FILE).read_text(encoding="utf-8"))
    assert info["push"] is True and {"pid", "cwd", "started"} <= set(info)  # pre_push_smoke.ps1 도 읽는다
    assert queue._holder().endswith("시작 · 푸시")
    queue.release()
    assert not Path(queue.INFO_FILE).exists()
    with held(queue.Mutex(queue.MUTEX_NAME)), held(queue.Mutex(queue.PUSH_SIGN_NAME)), held(queue.Mutex(queue.LINE_NAME)):
        pass


@pytest.mark.skipif(not WINDOWS, reason="Windows 뮤텍스")
@pytest.mark.parametrize("name", ["MUTEX_NAME", "PUSH_SIGN_NAME", "LINE_NAME"])
def test_a_window_that_died_does_not_block_the_line(queue, name):
    three = [queue.Mutex(n) for n in (queue.MUTEX_NAME, queue.PUSH_SIGN_NAME, queue.LINE_NAME)]  # 뮤텍스가 사라지지 않게 열어 둔다
    died = subprocess.run(
        [sys.executable, "-c", (
            "import importlib.util, os, sys\n"
            "spec = importlib.util.spec_from_file_location('q', sys.argv[1])\n"
            "q = importlib.util.module_from_spec(spec); spec.loader.exec_module(q)\n"
            "assert q.Mutex(sys.argv[2]).wait()\n"
            "os._exit(7)\n"
        ), str(QUEUE_FILE), getattr(queue, name)],
        timeout=60,
    )
    assert died.returncode == 7
    order: list[str] = []
    window = Window(queue, three, "next", push=False, order=order)
    window.start()
    assert window.finish() == ""
    assert order == ["next"]


def test_a_broken_sign_does_not_keep_the_turn(queue, monkeypatch):
    """차례를 얻은 뒤 표를 보다가 오류가 나도, 차례를 쥔 채로 남아 뒤 창을 막지 않는다."""
    done = []

    class Turn:
        def __init__(self, name):
            self.name = name

        def wait(self, _bell=None):
            if self.name == queue.PUSH_SIGN_NAME:
                raise OSError("broken")
            return True

        def release(self):
            done.append(("release", self.name))

        def close(self):
            done.append(("close", self.name))

    monkeypatch.setattr(queue, "Mutex", Turn)
    monkeypatch.setattr(queue, "Bell", FakeBell)
    assert queue.acquire() is False
    assert {name for what, name in done if what == "close"} == {queue.MUTEX_NAME, queue.PUSH_SIGN_NAME, queue.LINE_NAME}
    assert done.index(("release", queue.MUTEX_NAME)) < done.index(("close", queue.MUTEX_NAME))
