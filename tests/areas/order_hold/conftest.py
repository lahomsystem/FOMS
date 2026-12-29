"""보류 시험의 준비물."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

import foms
from tests.areas.order_hold.scene import Scene

AREAS = sorted(path.parent.name for path in Path(foms.__file__).parent.glob("areas/*/__init__.py"))


@pytest.fixture(autouse=True)
def _on(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FOMS_ORDER_HOLD", "1")
    monkeypatch.setenv("FOMS_REMAKE_ENABLED", "1")


@pytest.fixture
def scene(client: Any) -> Scene:
    return Scene(client)


@pytest.fixture(params=["옛 코드", "새 코드"])
def code(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> str:
    """같은 시험을 옛 코드로 한 번, 새 코드로 한 번 돌린다."""
    monkeypatch.setenv("FOMS_NEW_AREAS", ",".join(AREAS) if request.param == "새 코드" else "")
    return request.param
