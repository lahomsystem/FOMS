"""출고 배정 시험이 함께 쓰는 준비."""

from __future__ import annotations

import pytest

from foms.platform import area_switch
from tests.support.dashboard_cache_reset import (  # noqa: F401 — 불러오면 저절로 돈다
    reset_dashboard_cache,
)


@pytest.fixture()
def modes(monkeypatch) -> dict[str, str]:
    """시험이 고쳐 쓰는 스위치 값. 바꾸면 다음 요청부터 바로 먹는다."""
    chosen: dict[str, str] = {}
    monkeypatch.delenv(area_switch.LOCAL_ENV, raising=False)
    # 읽어 둔 스위치도 함께 되돌린다. 남겨 두면 바로 뒤의 시험이 3초 동안 새 코드로 돈다.
    monkeypatch.setattr(area_switch, "_remembered", area_switch.Remembered(float("-inf"), {}))
    monkeypatch.setattr(area_switch, "REMEMBER_SECONDS", 0)
    monkeypatch.setattr(area_switch, "_read", lambda: dict(chosen))
    return chosen
