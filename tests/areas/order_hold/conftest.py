"""보류 시험의 준비물."""

from __future__ import annotations

from typing import Any

import pytest

from tests.areas.order_hold.scene import Scene


@pytest.fixture(autouse=True)
def _on(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FOMS_ORDER_HOLD", "1")
    monkeypatch.setenv("FOMS_REMAKE_ENABLED", "1")


@pytest.fixture
def scene(client: Any) -> Scene:
    return Scene(client)


@pytest.fixture(params=["옛 코드"])
def code(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> str:
    """지금 쓰는 코드로 돌린다."""
    monkeypatch.setenv("FOMS_NEW_AREAS", "")
    return request.param
