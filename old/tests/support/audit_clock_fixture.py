"""audit_writer dedupe 창을 제어하는 가짜 시계 fixture — `fake_clock` 복사본을 한 곳으로 모았다.

각 시험 파일이 ``from tests.support.audit_clock_fixture import fake_clock  # noqa: F401`` 로 불러 쓴다.
"""

import pytest

from foms.services import audit_writer


@pytest.fixture
def fake_clock(monkeypatch):
    """dedupe 창을 제어하는 가짜 단조 시계(초 단위 수동 전진)."""

    class _Clock:
        def __init__(self) -> None:
            self.value = 1000.0

        def advance(self, seconds: float) -> None:
            self.value += seconds

    clock = _Clock()
    monkeypatch.setattr(audit_writer, "_monotonic", lambda: clock.value)
    return clock
