"""도면 담당과 전달 구역의 견주기 시험이 함께 쓰는 준비물."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from tests.areas.drawing_confirm.revision_sides import people
from tests.areas.drawing_handoff.handoff_sides import HandoffSides
from tests.support.menu_clock import menu_settings_stay_read  # noqa: F401 — 불러 두면 이 폴더의 시험에 모두 걸린다


@pytest.fixture
def both(app: Any, monkeypatch: Any) -> HandoffSides:
    """전달 취소 · 담당 지정 · 확인 단추의 옛 쪽과 새 쪽을 견주는 도구."""
    return HandoffSides(app, monkeypatch)


@pytest.fixture
def staff(app: Any) -> SimpleNamespace:
    """시험에 나오는 사람들."""
    return people()
