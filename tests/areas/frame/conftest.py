"""이 폴더의 시험은 옛 함수와 새 함수를 견준다. 스위치가 켜져 있으면 옛 이름도 새 함수를 불러 새것끼리 견주게 되므로 끄고 시작한다."""
from __future__ import annotations

import pytest


@pytest.fixture(autouse=True)
def _old_names_stay_old(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("FOMS_NEW_AREAS", raising=False)
