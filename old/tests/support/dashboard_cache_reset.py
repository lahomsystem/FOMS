"""대시보드 캐시 초기화 fixture — 본문이 같던 `_reset_cache` · `_reset_cache_runtime` 복사본을 한 곳으로 모았다.

각 시험 파일이 ``from tests.support.dashboard_cache_reset import reset_dashboard_cache as _reset_cache  # noqa: F401``
처럼 불러 쓴다(autouse 라 불러 오기만 해도 그 파일에서 돈다).
"""

import pytest

from foms.services.common import dashboard_cache as dc


@pytest.fixture(autouse=True)
def reset_dashboard_cache(monkeypatch):
    monkeypatch.delenv("REDIS_URL", raising=False)
    dc.reset_dashboard_cache_runtime_for_tests()
    yield
    dc.reset_dashboard_cache_runtime_for_tests()
