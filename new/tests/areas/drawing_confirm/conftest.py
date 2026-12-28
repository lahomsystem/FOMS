"""도면 확정 구역의 견주기 시험이 함께 쓰는 준비물."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from tests.areas.drawing_confirm.revision_sides import RevisionSides, people
from tests.support.menu_clock import menu_settings_stay_read  # noqa: F401 — 불러 두면 이 폴더의 시험에 모두 걸린다


@pytest.fixture
def both(app: Any, monkeypatch: Any) -> RevisionSides:
    """수정 요청의 옛 쪽과 새 쪽을 견주는 도구."""
    return RevisionSides(app, monkeypatch)


@pytest.fixture
def staff(app: Any) -> SimpleNamespace:
    """시험에 나오는 사람들."""
    return people()
