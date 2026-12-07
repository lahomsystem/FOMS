"""접목판 스위치 fixture — 세 시험 파일에 똑같이 복사돼 있던 `switches` 를 모았다.

시험 파일이 ``from tests.support.graft_switches import switches  # noqa: F401`` 로 불러 쓴다.
"""

from __future__ import annotations

import pytest

from foms.services.graft_flags import FLAGS


@pytest.fixture
def switches(monkeypatch):
    """접목판 스위치를 모두 끈 뒤 회사 지식 새 화면 · 할 일만 모두에게 켠다."""
    for env in FLAGS.values():
        monkeypatch.delenv(f"{env}_ENABLED", raising=False)
        monkeypatch.delenv(f"{env}_COHORT", raising=False)
    for env in ("FOMS_GRAFT_BRAIN_UI", "FOMS_GRAFT_ACTIONS"):
        monkeypatch.setenv(f"{env}_ENABLED", "1")
        monkeypatch.setenv(f"{env}_COHORT", "all")
    return monkeypatch
