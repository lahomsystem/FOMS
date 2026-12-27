"""도면 상세 구역의 견주기 시험이 함께 쓰는 준비물."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC
from types import SimpleNamespace
from typing import Any

import pytest
import time_machine

from tests.areas.drawing_workbench.drawer_world import NOW, person
from tests.support.menu_clock import menu_settings_stay_read  # noqa: F401 — 불러 두면 이 폴더의 시험에 모두 걸린다


@pytest.fixture
def staff(app: Any) -> SimpleNamespace:
    """시험에 나오는 사람들. ``stray`` 는 팀이 없는 직원, ``outsider`` 는 목록에 없는 팀의 직원이다."""
    return SimpleNamespace(me=person("홍길동", "DRAWING"), other=person("김철수", "DRAWING"), sales=person("이영희", "SALES"),
                           maker=person("이영희", "PRODUCTION"), admin=person("홍길동", None, "ADMIN"), stray=person("김철수", None),
                           outsider=person("김철수", "기타"))


@pytest.fixture
def fixed_now() -> Iterator[None]:
    """지어낸 주문의 날짜를 세는 날에 시계를 멈춘다."""
    with time_machine.travel(NOW.replace(tzinfo=UTC), tick=False):
        yield


@pytest.fixture(autouse=True)
def fresh_request_count(app: Any) -> Iterator[None]:
    """한 시간에 받는 요청 수를 시험마다 처음부터 센다. 여기서 연 화면이 다음 시험의 몫까지 쓰지 않는다."""
    def forget() -> None:
        for limiter in app.extensions.get("limiter", set()):
            limiter.reset()

    forget()
    yield
    forget()
