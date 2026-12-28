"""네이버 견줌 틀(``naver_twin``)의 무대. 옛것과 새것의 자리를 찾고, 바깥으로 나가는 자리에 가짜를 끼운다."""

from __future__ import annotations

import copy
import dataclasses
import datetime as dt
import importlib
import json
import math
import os
import random
import re
import sys
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from functools import cache
from pathlib import Path
from types import FunctionType, ModuleType, SimpleNamespace
from typing import TYPE_CHECKING, Any
from unittest import mock

import sqlalchemy as sa
import time_machine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from foms.core import settings as core_settings
from foms.platform import area_switch
from tests.support.naver_twin_text import real_now

if TYPE_CHECKING:
    from tests.support.naver_twin import Side

ROOT = Path(__file__).resolve().parents[2]
MOVES = ROOT / "tools/qa/moves/naver/R18-whole.json"
_QUEUE_HOME = "foms.services.jobs.queue"
_PUSH = "foms.services.notifications.push_sender:enqueue_push_for_notification"
_OUR_MODULES = {"foms", "services", "app", "db", "models"}
_REAL_SLEEP = time.sleep
_ADD_SETTING = core_settings._add_row
#: ``time_machine`` 이 멈추지 않는 시계들. 멈춘 ``time.time`` 을 따르게 한다.
_LOOSE_CLOCKS = {name: (getattr(time, name), clock) for name, clock in {
    "monotonic": lambda: time.time(), "perf_counter": lambda: time.time(),
    "monotonic_ns": lambda: time.time_ns(), "perf_counter_ns": lambda: time.time_ns()}.items()}
_SALT = b"$2b$04$" + b"." * 22


@dataclasses.dataclass
class Seen:
    """함수 하나가 한 일. 견주는 글은 ``text`` 에 갈래마다 들어 있다."""

    result: Any = None
    error: BaseException | None = None
    wire: list[dict[str, Any]] = dataclasses.field(default_factory=list)
    queue: list[tuple[str, tuple, dict]] = dataclasses.field(default_factory=list)
    db: dict[str, list[str]] = dataclasses.field(default_factory=dict)
    order: list[str] = dataclasses.field(default_factory=list)
    text: dict[str, str] = dataclasses.field(default_factory=dict)
    unanswered: list[str] = dataclasses.field(default_factory=list)


@cache
def _homes() -> dict[str, tuple[str, str, str]]:
    """``파일:이름`` → (옛 모듈, 새 모듈, 새 이름)."""
    homes = {}
    for new, move in json.loads(MOVES.read_text(encoding="utf-8"))["moves"].items():
        for source in move["from"]:
            path, _, names = source.partition(":")
            name, _, renamed = names.partition(" as ")
            homes[f"{Path(path).stem}:{name}"] = (_dotted(path), _dotted(new), renamed or name)
    return homes


def _dotted(path: str) -> str:
    return path.removesuffix(".py").replace("/", ".")


def places(name: str) -> list[tuple[ModuleType, str]]:
    """그 이름이 있는 모듈을 옛것, 새것 차례로. 표에 없는 모듈 길이면 하나뿐이다."""
    where, _, attr = name.partition(":")
    if name not in _homes() and "." not in where:
        raise LookupError(f"옮긴 표에 {name} 이 없습니다. '옛 파일 이름:이름' 이나 '모듈 길:이름' 으로 적어 주세요.")
    if name not in _homes():
        return [(importlib.import_module(where), attr)]
    old, new, renamed = _homes()[name]
    return [(importlib.import_module(old), attr), (importlib.import_module(new), renamed)]


def pair(name: str) -> tuple[Any, Any]:
    """이름 하나로 옛것과 새것을 찾는다."""
    found = [getattr(module, attr) for module, attr in places(name)]
    if len(found) != 2:
        raise LookupError(f"{name} 은 옮긴 표에 없어 새것을 찾을 수 없습니다. (옛 함수, 새 함수) 로 넘겨 주세요.")
    return found[0], found[1]


@cache
def load_all() -> None:
    """양쪽 모듈을 미리 다 읽는다. 가짜를 끼운 동안 처음 읽히는 모듈은 가짜를 문 채 남기 때문이다."""
    for module in sorted({module for home in _homes().values() for module in home[:2]}):
        importlib.import_module(module)
    importlib.import_module(_PUSH.partition(":")[0])


class NoWire(AssertionError):
    """답을 정해 주지 않은 요청이 네이버로 나가려 했다."""


class _Answer:
    def __init__(self, status: int, body: Any, headers: dict[str, str]) -> None:
        self.status_code, self.headers, self._body = status, headers, body
        self.text = body if isinstance(body, str) else json.dumps(body, ensure_ascii=False)

    def json(self) -> Any:
        return json.loads(self._body) if isinstance(self._body, str) else copy.deepcopy(self._body)


class Wire:
    """네이버로 나가는 자리에 끼우는 가짜 전송."""

    def __init__(self, seen: Seen, answers: Any) -> None:
        self._seen = seen
        self._answers = answers if callable(answers) or answers is None else iter(list(answers))

    def request(self, method: str, url: str, **sent: Any) -> _Answer:
        path = re.sub(r"^https?://[^/]+", "", url)
        self._seen.wire.append(copy.deepcopy({"method": method, "url": url, **sent}))
        self._seen.order.append(f"네이버 {method} {path}")
        answer = self._next(method, path, sent)
        if isinstance(answer, BaseException):
            raise answer
        status, body, headers = (*answer, {})[:3] if isinstance(answer, tuple) else (200, answer, {})
        return _Answer(status, body, headers)

    def _next(self, method: str, path: str, sent: dict[str, Any]) -> Any:
        answer = None
        if callable(self._answers):
            answer = self._answers(method, path, sent)
        elif self._answers is not None and not path.endswith("/oauth2/token"):
            answer = next(self._answers, None)
        if answer is None and self._answers is not None and path.endswith("/oauth2/token"):
            return {"access_token": "twin-token", "expires_in": 10800}
        if answer is None:
            self._seen.unanswered.append(f"{method} {path}")
            raise NoWire(f"답을 정해 주지 않은 요청이 네이버로 나가려 했습니다: {method} {path}")
        return answer


class _Queue:
    """RQ 대기열 자리에 끼우는 가짜."""

    connection = None

    def __init__(self, seen: Seen) -> None:
        self._seen = seen

    def enqueue(self, job: Any, *args: Any, **kwargs: Any) -> Any:
        name = job if isinstance(job, str) else job.__qualname__
        note(self._seen, f"대기열 {name}", args, kwargs)
        job_id = kwargs.get("job_id", "twin-job")
        return SimpleNamespace(id=job_id, get_id=lambda: job_id)


def note(seen: Seen, name: str, args: tuple, kwargs: dict) -> None:
    seen.queue.append((name, args, kwargs))
    seen.order.append(name)


@contextmanager
def stage(side: Side, swaps: dict[str, Callable[[Seen], Any]], now: dt.datetime, queue_on: bool) -> Iterator[None]:
    """시각 · 난수 · 바깥으로 나가는 자리에 가짜를 끼운다."""
    if abs(now.replace(tzinfo=None) - real_now()) < dt.timedelta(days=1):
        raise ValueError("멈춰 둘 시각은 오늘에서 하루 넘게 떨어져야 합니다. 가까우면 DB 가 찍은 시각과 가릴 수 없습니다.")
    seen, dice = side.seen, random.Random(0)
    fakes = {name: build(seen) for name, build in {**_standing_fakes(queue_on), **swaps}.items()}
    dice_state = random.getstate()
    with (time_machine.travel(now, tick=False) as clock, mock.patch.dict(os.environ),
          mock.patch.object(os, "urandom", dice.randbytes), mock.patch.object(random, "_urandom", dice.randbytes),
          mock.patch("bcrypt.gensalt", lambda *_args, **_kwargs: _SALT),
          mock.patch.multiple(time, **{name: fake for name, (_real, fake) in _LOOSE_CLOCKS.items()})):
        os.environ.pop("REDIS_URL", None)
        os.environ.update(NAVER_COMMERCE_CLIENT_ID="twin-client", NAVER_COMMERCE_CLIENT_SECRET=_SALT.decode())
        random.seed(0)

        def rest(seconds: float) -> None:
            seen.order.append(f"기다림 {seconds:g}초")
            clock.shift(seconds)

        try:
            with mock.patch.object(time, "sleep", rest), _clients(side, rest), _everywhere(fakes, rest), _old_stays_old():
                _forget(side)
                yield
        finally:
            random.setstate(dice_state)
            _forget(side)


@contextmanager
def _old_stays_old() -> Iterator[None]:
    """옛 함수 맨 위의 갈림 줄이 스위치를 읽으러 DB 에 가지 않고 늘 옛 코드로 가게 한다."""
    gates = [mock.patch.object(module, "uses_new", lambda _name: False) for module in _our_modules()
             if hasattr(module, "uses_new") and not module.__name__.startswith(("foms.core", "foms.platform"))]
    # 템플릿이 묻는 스위치. 멈춘 시계로 보면 늘 읽은 지 오래된 값이라 먼저 도는 쪽만 DB 를 읽게 된다.
    gates.append(mock.patch.object(area_switch, "REMEMBER_SECONDS", math.inf))
    for gate in gates:
        gate.start()
    try:
        yield
    finally:
        for gate in gates:
            gate.stop()


def _standing_fakes(queue_on: bool) -> dict[str, Callable[[Seen], Any]]:
    """늘 끼우는 가짜."""
    status = {"state": "reachable" if queue_on else "disabled", "worker_count": int(queue_on),
              "worker_count_known": True}

    def push(seen: Seen) -> Any:
        def fake(notification_id: int, db: Any = None) -> dict[str, Any]:
            note(seen, "푸시 enqueue_push_for_notification", (notification_id,), {})
            return {"enqueued": True, "reason": None}

        return fake

    return {
        f"{_QUEUE_HOME}:get_rq_queue": lambda seen: (lambda: _Queue(seen) if queue_on else None),
        f"{_QUEUE_HOME}:get_rq_worker_count": lambda _seen: (lambda q=None: int(queue_on)),
        f"{_QUEUE_HOME}:get_rq_runtime_status": lambda _seen: (lambda: dict(status)),
        _PUSH: push,
    }


@contextmanager
def _clients(side: Side, rest: Callable[[float], None]) -> Iterator[None]:
    """안에서 스스로 만든 클라이언트도 가짜 전송을 쓰게 한다. 기다림은 적기만 하고 바로 지나간다."""
    patches = []
    for client in pair("client:NaverCommerceClient"):
        real = client.__init__

        def build(self: Any, *args: Any, _real: Any = real, **kwargs: Any) -> None:
            _real(self, *args, **{**kwargs, "sleep": rest, "transport": kwargs.get("transport") or side.wire})

        patches.append(mock.patch.object(client, "__init__", build))
    for spacer in pair("client:CLAIM_CALL_SPACER"):
        patches.append(mock.patch.multiple(spacer, _next_at=None, _clock=lambda: time.time()))
    for patch in patches:
        patch.start()
    try:
        yield
    finally:
        for patch in reversed(patches):
            patch.stop()


@contextmanager
def _everywhere(fakes: dict[str, Any], rest: Callable[[float], None]) -> Iterator[None]:
    """이름을 가져다 쓰는 모듈마다 가짜를 끼우고, 끝나면 되돌린다."""
    timers = [(_REAL_SLEEP, rest), *_LOOSE_CLOCKS.values()]
    there: dict[int, Any] = {id(real): fake for real, fake in timers}
    back: dict[int, list[Any]] = {id(fake): [real] for real, fake in timers}
    for name, fake in fakes.items():
        for module, attr in places(name):
            real = getattr(module, attr)
            if real is None or isinstance(real, (bool, int, str, float, tuple, frozenset)):
                raise TypeError(f"{name} 은 값이라 가져다 쓴 곳을 찾을 수 없습니다. monkeypatch 로 자리마다 바꿔 주세요.")
            there[id(real)] = fake
            back.setdefault(id(fake), []).append(real)
    undo: list[tuple[ModuleType, str, Any]] = []
    sleepers: list[tuple[FunctionType, dict]] = []
    for module in _our_modules():
        for attr, value in list(vars(module).items()):
            if id(value) in there:
                undo.append((module, attr, value))
                setattr(module, attr, there[id(value)])
            elif type(value) is FunctionType and _REAL_SLEEP in (value.__kwdefaults__ or {}).values():
                sleepers.append((value, value.__kwdefaults__))
                value.__kwdefaults__ = {key: rest if item is _REAL_SLEEP else item
                                        for key, item in value.__kwdefaults__.items()}
    known = set(sys.modules)
    try:
        yield
    finally:
        for module, attr, value in undo:
            setattr(module, attr, value)
        for function, defaults in sleepers:
            function.__kwdefaults__ = defaults
        # 도는 동안 처음 읽힌 모듈은 가짜를 물고 있다. 새 구역이면 새것(뒤), 아니면 옛것(앞)으로 돌려놓는다.
        for name in set(sys.modules) - known:
            for attr, value in list(vars(sys.modules[name]).items()):
                if id(value) in back:
                    setattr(sys.modules[name], attr, back[id(value)][-1 if name.startswith("foms.areas.") else 0])


def _our_modules() -> list[ModuleType]:
    return [module for name, module in list(sys.modules.items())
            if name.partition(".")[0] in _OUR_MODULES and isinstance(module, ModuleType)]


def _forget(side: Side) -> None:
    """앞서 돈 쪽이 기억해 둔 값이 다음 쪽에 실리지 않게 한다."""
    for reset in pair("triage_count:reset_triage_count_cache_for_tests"):
        reset()
    if side.session is not None:
        from tests.conftest import _reset_db_derived_process_caches

        _reset_db_derived_process_caches()


@contextmanager
def journal(seen: Seen) -> Iterator[None]:
    """commit · rollback · 저장점이 언제 일어났는지 적는다."""
    inside = [False]
    making_setting = [False]

    def make_setting(*args: Any) -> None:
        """바탕의 설정 문은 새 줄을 저장점 안에서 넣는다. 옛 코드에는 없던 것이라 적지 않는다."""
        making_setting[0] = True
        try:
            _ADD_SETTING(*args)
        finally:
            making_setting[0] = False

    def before_commit(session: Any) -> None:
        inside[0] = not session.in_nested_transaction()

    def after_commit(session: Any) -> None:
        if not session.in_nested_transaction():  # 저장점을 거두는 것도 여기로 온다. 그것은 따로 적는다.
            inside[0] = False
            seen.order.append("commit")

    def raw_commit(_connection: Any) -> None:
        if not inside[0]:
            seen.order.append("commit(따로 연 연결)")

    def rollback(_connection: Any) -> None:
        inside[0] = False
        seen.order.append("rollback")

    def noted(text: str) -> Callable:
        return lambda *_args: None if making_setting[0] else seen.order.append(text)

    events = [
        (Session, "before_commit", before_commit), (Session, "after_commit", after_commit),
        (Engine, "commit", raw_commit), (Engine, "rollback", rollback), (Engine, "savepoint", noted("저장점 만듦")),
        (Engine, "release_savepoint", noted("저장점 거둠")),
        (Engine, "rollback_savepoint", noted("저장점으로 되돌림")),
    ]
    for target, name, listener in events:
        sa.event.listen(target, name, listener)
    try:
        with mock.patch.object(core_settings, "_add_row", make_setting):
            yield
    finally:
        for target, name, listener in events:
            sa.event.remove(target, name, listener)
