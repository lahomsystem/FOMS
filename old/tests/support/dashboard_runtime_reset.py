"""대시보드 캐시 실행 상태 초기화 fixture — 본문이 같던 `_reset_dashboard_cache_runtime` 복사본을 한 곳으로 모았다.

``tests.support.dashboard_cache_reset`` 의 fixture 와 달리 ``REDIS_URL`` 환경변수는 건드리지 않는다.
각 시험 파일이 ``from tests.support.dashboard_runtime_reset import reset_dashboard_cache_runtime as
_reset_dashboard_cache_runtime  # noqa: F401`` 처럼 불러 쓴다(autouse 라 불러 오기만 해도 그 파일에서 돈다).
"""

import pytest


@pytest.fixture(autouse=True)
def reset_dashboard_cache_runtime():
    from foms.services.common import dashboard_cache as dc

    dc.reset_dashboard_cache_runtime_for_tests()
    yield
    dc.reset_dashboard_cache_runtime_for_tests()
