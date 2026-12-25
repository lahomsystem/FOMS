"""네이버 스위치를 켜고 돌리면 이 폴더의 시험이 새 코드를 부르게 한다."""
from __future__ import annotations

import pytest

from tests.support import naver_old_names


def pytest_configure(config: pytest.Config) -> None:
    naver_old_names.start(config)
