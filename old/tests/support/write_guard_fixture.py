"""write guard 를 시험 동안만 켜는 fixture — 본문이 같던 `guard_on` 복사본을 한 곳으로 모았다.

각 시험 파일이 ``from tests.support.write_guard_fixture import guard_on  # noqa: F401`` 로 불러 쓴다.
"""

import pytest


@pytest.fixture
def guard_on(app):
    """이 테스트 동안만 공용 CSRF/Origin write guard 를 강제 활성화하고 원복한다."""
    sentinel = object()
    prev = app.config.get("WRITE_GUARD_ENABLED", sentinel)
    app.config["WRITE_GUARD_ENABLED"] = True
    yield
    if prev is sentinel:
        app.config.pop("WRITE_GUARD_ENABLED", None)
    else:
        app.config["WRITE_GUARD_ENABLED"] = prev
