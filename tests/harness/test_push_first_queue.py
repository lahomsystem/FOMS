"""큰 시험 줄에서 푸시가 먼저 가는지(tests/_big_run_lock.py) — 설계서 docs/specs/2026-12-22-push-faster_SPEC.md §2.3.

순서 시험은 가짜 뮤텍스로 어디서나(리눅스 CI 포함) 돌고, Windows 에서는 진짜 뮤텍스로도 한 번 더 돈다.
진짜 뮤텍스는 시험마다 새 이름을 쓴다. 지금 이 PC 에서 실제로 도는 줄은 건드리지 않는다.
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import threading
import types
import uuid
from contextlib import contextmanager
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
QUEUE_FILE = ROOT / "tests/_big_run_lock.py"
WINDOWS = sys.platform == "win32"
SOON = 10  # 이 안에 끝나야 하는 초. 붐비는 PC 에서도 넉넉하다


class FakeMutex:
    """한 프로세스 안에서 도는 뮤텍스."""

    def __init__(self) -> None:
        self._lock = threading.Lock()

    def wait(self, timeout_ms: int) -> bool:
        return self._lock.acquire(timeout=timeout_ms / 1000) if timeout_ms else self._lock.acquire(blocking=False)

    def release(self) -> None:
        self._lock.release()


@pytest.fixture
def queue(tmp_path, monkeypatch):
    """줄 서기 모듈을 따로 한 벌 부른다 — 이 시험을 돌리는 pytest 가 쓰는 것과 섞이지 않게."""
    spec = importlib.util.spec_from_file_location("big_run_lock_under_test", QUEUE_FILE)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.MUTEX_NAME = f"Local\\FOMS_TEST_TURN_{uuid.uuid4().hex}"
    mod.PUSH_SIGN_NAME = f"Local\\FOMS_TEST_SIGN_{uuid.uuid4().hex}"
    mod.INFO_FILE = str(tmp_path / "holder.json")
    mod.WAIT_STEP_MS = 20
    mod.GIVE_WAY_PAUSE_S = 0.02
    monkeypatch.delenv(mod.PUSH_RUN_ENV, raising=False)
    monkeypatch.delenv("FOMS_PYTEST_NO_LOCK", raising=False)
    return mod


@pytest.fixture(params=["fake", pytest.param("real", marks=pytest.mark.skipif(not WINDOWS, reason="Windows 뮤텍스"))])
def pair(request, queue):
    """(차례, 푸시가 기다린다는 표)"""
    if request.param == "fake":
        return FakeMutex(), FakeMutex()
    return queue.Mutex(queue.MUTEX_NAME), queue.Mutex(queue.PUSH_SIGN_NAME)


@contextmanager
def held(mutex):
    """다른 창(스레드)이 mutex 를 쥐고 있는 동안. 진짜 뮤텍스는 쥔 스레드가 놓아야 한다."""
    got, let_go = threading.Event(), threading.Event()

    def hold() -> None:
        assert mutex.wait(1000)
        got.set()
        let_go.wait(SOON)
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
        self.got = self.queue.take_turn(*self.pair, self.push, self._say)
        if self.got:
            self.order.append(self.name)
            self.pair[0].release()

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
    with held(pair[0]), held(pair[1]):  # 차례도 표도 남에게 비어 있다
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


def test_a_run_that_waited_long_enough_stops_giving_way(queue, pair):
    queue.GIVE_WAY_S = 0
    order: list[str] = []
    with held(pair[1]):
        window = Window(queue, pair, "other", push=False, order=order)
        window.start()
        window.finish()
    assert order == ["other"]


def test_pushes_go_in_the_order_they_came(queue, pair):
    order: list[str] = []
    with held(pair[1]) as earlier_push_left:
        later = Window(queue, pair, "later push", push=True, order=order).start_and_wait_in_line()
        assert "먼저 온 푸시 뒤에서 기다립니다" in later.said[0]
        assert order == []
        earlier_push_left()
        later.finish()
    assert order == ["later push"]


@pytest.mark.parametrize("push, busy", [(True, 0), (True, 1), (False, 0)], ids=["push-turn", "push-sign", "other-turn"])
def test_the_time_limit_lets_a_run_go_ahead_and_leaves_no_sign(queue, pair, push, busy):
    queue.MAX_WAIT_S = 0
    order: list[str] = []
    with held(pair[busy]):
        window = Window(queue, pair, "w", push=push, order=order)
        window.start()
        assert "기다리지 않고 시작합니다" in window.finish()
        assert window.got is False
    with held(pair[1]):  # 포기한 푸시가 표를 쥐고 있지 않다
        pass


def test_limits_are_thirty_minutes_in_all_and_fifteen_of_giving_way(queue):
    assert (queue.MAX_WAIT_S, queue.GIVE_WAY_S) == (30 * 60, 15 * 60)


# --- pytest 에 물린 곳 -----------------------------------------------------------------------
@pytest.mark.parametrize("env, push", [({"FOMS_PYTEST_PUSH_RUN": "1"}, True), ({}, False), ({"FOMS_PYTEST_PUSH_RUN": "0"}, False)])
def test_configure_tells_push_runs_apart(queue, monkeypatch, env, push):
    calls = []
    monkeypatch.setattr(queue, "acquire", lambda config, push: calls.append(push))
    monkeypatch.setattr(queue, "should_lock", lambda *_args: True)
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    queue.configure(types.SimpleNamespace(option=types.SimpleNamespace(numprocesses=8)))
    assert calls == [push]


@pytest.mark.skipif(not WINDOWS, reason="Windows 뮤텍스")
def test_acquire_writes_who_runs_and_release_cleans_up(queue):
    assert queue.acquire(None, push=True) is True
    info = json.loads(Path(queue.INFO_FILE).read_text(encoding="utf-8"))
    assert info["push"] is True and {"pid", "cwd", "started"} <= set(info)  # pre_push_smoke.ps1 도 읽는다
    assert queue._holder().endswith("시작 · 푸시")
    queue.release()
    assert not Path(queue.INFO_FILE).exists()
    with held(queue.Mutex(queue.MUTEX_NAME)), held(queue.Mutex(queue.PUSH_SIGN_NAME)):
        pass


@pytest.mark.skipif(not WINDOWS, reason="Windows 뮤텍스")
@pytest.mark.parametrize("name", ["MUTEX_NAME", "PUSH_SIGN_NAME"])
def test_a_window_that_died_does_not_block_the_line(queue, name):
    turn, sign = queue.Mutex(queue.MUTEX_NAME), queue.Mutex(queue.PUSH_SIGN_NAME)  # 뮤텍스가 사라지지 않게 열어 둔다
    died = subprocess.run(
        [sys.executable, "-c", (
            "import importlib.util, os, sys\n"
            "spec = importlib.util.spec_from_file_location('q', sys.argv[1])\n"
            "q = importlib.util.module_from_spec(spec); spec.loader.exec_module(q)\n"
            "assert q.Mutex(sys.argv[2]).wait(0)\n"
            "os._exit(7)\n"
        ), str(QUEUE_FILE), getattr(queue, name)],
        timeout=60,
    )
    assert died.returncode == 7
    order: list[str] = []
    window = Window(queue, (turn, sign), "next", push=False, order=order)
    window.start()
    assert window.finish() == ""
    assert order == ["next"]


def test_a_broken_sign_does_not_keep_the_turn(queue, monkeypatch):
    """차례를 얻은 뒤 표를 보다가 오류가 나도, 차례를 쥔 채로 남아 뒤 창을 막지 않는다."""
    done = []

    class Turn:
        def __init__(self, name):
            self.name = name

        def wait(self, _ms):
            if self.name == queue.PUSH_SIGN_NAME:
                raise OSError("broken")
            return True

        def release(self):
            done.append(("release", self.name))

        def close(self):
            done.append(("close", self.name))

    monkeypatch.setattr(queue, "Mutex", Turn)
    assert queue.acquire() is False
    assert done.index(("release", queue.MUTEX_NAME)) < done.index(("close", queue.MUTEX_NAME))
