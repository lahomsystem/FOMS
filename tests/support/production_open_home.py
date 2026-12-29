"""생산 화면을 태블릿 · 휴대폰에서 여는 시험의 준비물."""
from __future__ import annotations

import pytest

__all__ = ["PHONE", "cohort"]

PHONE = {"foms_ptr": "coarse", "foms_vw": "narrow", "foms_scr": "844"}


@pytest.fixture
def cohort(monkeypatch):
    """모든 계정에 태블릿 · 폰 화면을 켠다. 이것이 없으면 도면 카드가 그려지지 않는다."""
    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true")
    monkeypatch.setenv("FOMS_V3_SHELL_COHORT", "all")
