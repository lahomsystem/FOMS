"""도면 고치기 견주기 시험이 함께 쓰는 준비물."""

from __future__ import annotations

from typing import Any

import pytest

from tests.areas.drawing_fix.both_sides import BothSides
from tests.support.drawing_fix_transfer_seed import team  # noqa: F401 — 준비물을 이 폴더의 시험에 내준다
from tests.support.menu_clock import menu_settings_stay_read  # noqa: F401 — 불러 두면 이 폴더의 시험에 모두 걸린다


@pytest.fixture
def both(app: Any, monkeypatch: Any) -> BothSides:
    """옛 쪽과 새 쪽을 견주는 도구."""
    return BothSides(app, monkeypatch)
