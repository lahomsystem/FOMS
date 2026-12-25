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
    monkeypatch.setattr(area_switch, "REMEMBER_SECONDS", 0)
    monkeypatch.setattr(area_switch, "_read", lambda: dict(chosen))
    return Bench(monkeypatch, chosen)
