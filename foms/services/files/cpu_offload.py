"""무거운 C 계산(Pillow 등)을 gevent 로 패치된 web 에서 다른 요청을 멈추지 않게 돌리는 도우미.

설계서 docs/specs/2026-12-19-image-work-off-web_SPEC.md 5절.

- threading 이 gevent 로 패치된 프로세스(web)면 전용 ``gevent.threadpool.ThreadPool`` (진짜 스레드)에서
  돌리고, 끝날 때까지 양보하며 기다린다. ``ThreadPoolExecutor`` 는 패치되면 그린렛이라 도움이 안 된다.
- 패치되지 않은 곳(RQ 일꾼 · 시험 · 스크립트)이나 ``FOMS_CPU_OFFLOAD=off`` 면 그 자리에서 부른다.
- 예외는 부른 쪽으로 그대로 올라온다.
- 넘기는 함수는 바이트를 받아 바이트를 돌려주는 순수 계산만 한다. DB 세션 · 저장소 · Flask ``g`` ·
  ``request`` 는 스레드 안에서 쓰지 않는다.
"""

from __future__ import annotations

import os
import threading
from typing import Any, Callable, TypeVar

T = TypeVar("T")

_POOL_SIZE = 1
_pool: Any = None
_pool_lock = threading.Lock()
_named_pools: dict[str, Any] = {}


def _offload_enabled() -> bool:
    return os.environ.get("FOMS_CPU_OFFLOAD", "").strip().lower() not in {"off", "0", "false", "no"}


def _threading_is_gevent_patched() -> bool:
    try:
        from gevent import monkey
    except ImportError:
        return False
    return bool(monkey.is_module_patched("threading"))


def _get_pool() -> Any:
    global _pool
    if _pool is None:
        with _pool_lock:
            if _pool is None:
                from gevent.threadpool import ThreadPool

                # hub.threadpool(DNS 등에 쓰임)과 따로 둔다.
                _pool = ThreadPool(_POOL_SIZE)
    return _pool


def _get_named_pool(name: str) -> Any:
    """이름 붙은 전용 풀(스레드 하나)을 처음 부를 때 만든다. 공용 풀과 줄을 같이 서지 않는다."""
    pool = _named_pools.get(name)
    if pool is None:
        with _pool_lock:
            pool = _named_pools.get(name)
            if pool is None:
                from gevent.threadpool import ThreadPool

                pool = ThreadPool(_POOL_SIZE)
                _named_pools[name] = pool
    return pool


def run_cpu_dedicated(name: str, fn: Callable[..., T], *args: Any) -> T:
    """:func:`run_cpu` 와 같되 ``name`` 전용 풀에서 돌린다.

    오래 걸리는 일(공유 합본 그림)이 펜 메모 · HEIC 변환 · 도면 자르기와 한 스레드를 나눠 쓰며
    그들을 줄 세우지 않게 한다. 패치되지 않았거나 끄면 그 자리에서 부른다.
    """
    if not _offload_enabled() or not _threading_is_gevent_patched():
        return fn(*args)
    return _unwrap(_get_named_pool(name).spawn(_capture, fn, *args).get())


def run_cpu(fn: Callable[..., T], *args: Any) -> T:
    """``fn(*args)`` 를 돌려준다. 패치된 web 이면 진짜 스레드에서, 아니면 그 자리에서."""
    if not _offload_enabled() or not _threading_is_gevent_patched():
        return fn(*args)
    return _unwrap(_get_pool().spawn(_capture, fn, *args).get())


def _capture(fn: Callable[..., T], *args: Any) -> tuple[bool, Any]:
    """스레드 안에서 ``fn`` 을 돌려 ``(성공 여부, 값 또는 예외)`` 로 돌려준다.

    예외를 스레드 밖으로 내보내면 gevent 가 평범한 거절(깨진 그림 · 펜 기록 거절)도 오류 내역과 함께 stderr 에 찍는다.
    """
    try:
        return True, fn(*args)
    except BaseException as exc:  # noqa: BLE001  # failopen: intentional: 삼키지 않는다 — 부른 쪽 그린렛에서 같은 객체를 다시 올린다(_unwrap)
        return False, exc


def _unwrap(outcome: tuple[bool, Any]) -> Any:
    """:func:`_capture` 결과를 풀어, 예외였으면 부른 쪽에서 같은 객체(종류 · 내용 · traceback)를 다시 올린다."""
    ok, value = outcome
    if ok:
        return value
    raise value
