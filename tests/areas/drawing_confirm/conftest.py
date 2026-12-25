"""도면 확정 구역의 견주기 시험이 함께 쓰는 준비물."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from tests.areas.drawing_confirm.revision_sides import RevisionSides, people


@pytest.fixture
def both(app: Any, monkeypatch: Any) -> RevisionSides:
    """수정 요청의 옛 쪽과 새 쪽을 견주는 도구."""
    return RevisionSides(app, monkeypatch)


@pytest.fixture
def staff(app: Any) -> SimpleNamespace:
    """시험에 나오는 사람들."""
    return people()
