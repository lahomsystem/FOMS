"""AS 일정 추천 시험이 함께 쓰는 것."""

from __future__ import annotations

import pytest

from foms.platform import area_switch
from tests.areas.ship_recommend.compare import Bench


@pytest.fixture()
def bench(client, monkeypatch) -> Bench:
    """옛 코드와 새 코드를 스위치로 바꿔 가며 견주는 자리."""
    chosen: dict[str, str] = {}
    monkeypatch.delenv(area_switch.LOCAL_ENV, raising=False)
    # 읽어 둔 스위치도 함께 되돌린다. 남겨 두면 바로 뒤의 시험이 3초 동안 새 코드로 돈다.
    monkeypatch.setattr(area_switch, "_remembered", area_switch.Remembered(float("-inf"), {}))
    monkeypatch.setattr(area_switch, "REMEMBER_SECONDS", 0)
    monkeypatch.setattr(area_switch, "_read", lambda: dict(chosen))
    return Bench(monkeypatch, chosen)
