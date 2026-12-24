"""``run_cpu``: 패치 안 된 곳 · 스위치 꺼짐에서는 그 자리 실행, 예외는 그대로 올라온다."""

from __future__ import annotations

import threading

import pytest

from foms.services.files import cpu_offload
from foms.services.files.cpu_offload import run_cpu


def _where(x: int, y: int = 0) -> tuple[int, int]:
    return x + y, threading.get_ident()


def test_runs_in_place_when_not_patched(monkeypatch):
    monkeypatch.delenv("FOMS_CPU_OFFLOAD", raising=False)
    monkeypatch.setattr(cpu_offload, "_threading_is_gevent_patched", lambda: False)
    monkeypatch.setattr(cpu_offload, "_get_pool", lambda: pytest.fail("풀을 만들면 안 된다"))
    assert run_cpu(_where, 2, 3) == (5, threading.get_ident())


@pytest.mark.parametrize("value", ["off", "OFF", "0", "false"])
def test_switch_off_runs_in_place_even_if_patched(monkeypatch, value):
    monkeypatch.setenv("FOMS_CPU_OFFLOAD", value)
    monkeypatch.setattr(cpu_offload, "_threading_is_gevent_patched", lambda: True)
    monkeypatch.setattr(cpu_offload, "_get_pool", lambda: pytest.fail("풀을 만들면 안 된다"))
    assert run_cpu(_where, 1, 1) == (2, threading.get_ident())


def test_exception_propagates_in_place(monkeypatch):
    monkeypatch.setattr(cpu_offload, "_threading_is_gevent_patched", lambda: False)

    def boom():
        raise ValueError("깨짐")

    with pytest.raises(ValueError, match="깨짐"):
        run_cpu(boom)


def test_unpatched_test_process_is_not_offloaded(monkeypatch):
    """시험 프로세스는 gevent 로 패치되지 않으므로 기본값으로도 그 자리에서 돈다."""
    monkeypatch.delenv("FOMS_CPU_OFFLOAD", raising=False)
    assert run_cpu(_where, 4)[1] == threading.get_ident()
