"""출고 설정 시험이 함께 쓰는 준비."""

from __future__ import annotations

import pytest

from tests.areas.ship_assign.conftest import modes, reset_dashboard_cache  # noqa: F401 — 불러오면 쓸 수 있다
from tests.areas.shipment.switch_pair import SwitchPair


@pytest.fixture()
def pair(client, monkeypatch, modes) -> SwitchPair:  # noqa: F811 — 위에서 불러온 준비를 받는다
    """옛 코드와 새 코드를 견주는 도구."""
    return SwitchPair(client, monkeypatch, modes, "ship_setup")
