"""도면 작업 목록 구역의 견주기 시험이 함께 쓰는 준비물."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC
from types import SimpleNamespace
from typing import Any

import pytest
import time_machine

from tests.areas.drawing_workbench.drawer_sides import DrawerSides
from tests.areas.drawing_workbench.drawer_world import NOW, person
from tests.support.menu_clock import menu_settings_stay_read  # noqa: F401 — 불러 두면 이 폴더의 시험에 모두 걸린다


@pytest.fixture
def drawer(client: Any, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture) -> DrawerSides:
    """요청 서랍의 옛 주소와 새 주소를 견주는 도구. 서랍 스위치는 켜 둔다."""
    monkeypatch.setenv("FOMS_DRAWING_REQUEST_DRAWER", "1")
    return DrawerSides(client, monkeypatch, caplog)


@pytest.fixture
def staff(app: Any) -> SimpleNamespace:
    """시험에 나오는 사람들."""
    return SimpleNamespace(me=person("홍길동", "DRAWING"), other=person("김철수", "DRAWING"), sales=person("이영희", "SALES"),
                           maker=person("이영희", "PRODUCTION"), admin=person("홍길동", None, "ADMIN"))


@pytest.fixture
def fixed_now() -> Iterator[None]:
    """지어낸 주문의 날짜를 세는 날에 시계를 멈춘다."""
    with time_machine.travel(NOW.replace(tzinfo=UTC), tick=False):
        yield
