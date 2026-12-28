"""솔라피(알림톡) 시험 fixture — 본문이 같던 복사본을 한 곳으로 모았다.

각 시험 파일이 ``from tests.support.solapi_fixtures import stub_solapi_ok  # noqa: F401`` 처럼 불러 쓴다.
``solapi_env_lahom_only`` 는 ``solapi_env`` 이름으로 가져다 쓴다
(``... import solapi_env_lahom_only as solapi_env  # noqa: F401``).
"""

import pytest

from foms.services import kakao_alimtalk as ka
from tests.support import alimtalk_paths


@pytest.fixture
def stub_solapi_ok(monkeypatch):
    calls: list[dict] = []

    def _fake(**kwargs) -> str:
        calls.append(kwargs)
        return "MSG-1"

    # 스위치를 켜도 옛 코드를 부르는 길이 남아 있어, 옛 자리와 새 자리를 함께 막는다.
    monkeypatch.setattr(ka, "_solapi_send", _fake)
    monkeypatch.setattr(*alimtalk_paths.patch_target("_solapi_send"), _fake)
    return calls


@pytest.fixture
def solapi_env(monkeypatch):
    monkeypatch.setenv("SOLAPI_API_KEY", "key")
    monkeypatch.setenv("SOLAPI_API_SECRET", "secret")
    monkeypatch.setenv("SOLAPI_SENDER_PHONE", "0212345678")
    monkeypatch.setenv("SOLAPI_PF_ID_LAHOM", "PF-LAHOM")
    monkeypatch.setenv("SOLAPI_TEMPLATE_MEASURE_ID_LAHOM", "TPL-LAHOM")


@pytest.fixture
def solapi_env_lahom_only(monkeypatch):
    """공통 자격증명 + 라홈 프로필만 구성(하우드는 미구성 — 라홈 브랜드만 발송 가능한 환경)."""
    monkeypatch.setenv("SOLAPI_API_KEY", "key")
    monkeypatch.setenv("SOLAPI_API_SECRET", "secret")
    monkeypatch.setenv("SOLAPI_SENDER_PHONE", "0212345678")
    monkeypatch.setenv("SOLAPI_PF_ID_LAHOM", "PF-LAHOM")
    monkeypatch.setenv("SOLAPI_TEMPLATE_MEASURE_ID_LAHOM", "TPL-LAHOM")
    monkeypatch.delenv("SOLAPI_PF_ID_HAUD", raising=False)
    monkeypatch.delenv("SOLAPI_TEMPLATE_MEASURE_ID_HAUD", raising=False)
    monkeypatch.delenv("SOLAPI_SENDER_PHONE_LAHOM", raising=False)
    monkeypatch.delenv("SOLAPI_SENDER_PHONE_HAUD", raising=False)
