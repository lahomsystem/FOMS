"""보류 시험의 준비물."""

from __future__ import annotations

from typing import Any

import pytest

from tests.areas.order_hold.scene import Scene


@pytest.fixture(autouse=True)
def _on(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FOMS_ORDER_HOLD", "1")


@pytest.fixture
def scene(client: Any) -> Scene:
    return Scene(client)
