"""시험 여러 곳에서 똑같이 쓰는 정책 가드 fixture 모음.

각 시험 파일이 ``from tests.support.policy_fixtures import policy_on  # noqa: F401`` 로 불러 쓴다.
"""

import pytest


@pytest.fixture
def policy_on(app):
    """이 테스트 동안만 AUTH-01 정책 가드를 강제 활성화하고 원복한다(cross-test 오염 방지)."""
    sentinel = object()
    prev = app.config.get("AUTH_POLICY_ENABLED", sentinel)
    app.config["AUTH_POLICY_ENABLED"] = True
    yield
    if prev is sentinel:
        app.config.pop("AUTH_POLICY_ENABLED", None)
    else:
        app.config["AUTH_POLICY_ENABLED"] = prev
