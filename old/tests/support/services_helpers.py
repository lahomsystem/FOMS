"""tests/services 여러 파일이 똑같이 쓰는 fixture 모음.

각 시험 파일이 ``from tests.support.services_helpers import workbench_on  # noqa: F401`` 처럼 불러 쓴다.
"""

from __future__ import annotations

import pytest

from foms.services.datetime_kst import get_today_kst


@pytest.fixture()
def workbench_on(monkeypatch):
    """워크벤치 게이트를 켠다(전역 on + 코호트 all)."""
    monkeypatch.setenv("FOMS_NAVER_WORKBENCH_ENABLED", "1")
    monkeypatch.setenv("FOMS_NAVER_WORKBENCH_COHORT", "all")
    yield


@pytest.fixture()
def today() -> str:
    """오늘(KST).

    Returns:
        ``YYYY-MM-DD``.
    """
    return get_today_kst().strftime("%Y-%m-%d")
