"""이 폴더의 시험은 옛 함수와 새 함수를 견준다. 스위치가 켜져 있으면 옛 이름도 새 함수를 불러 새것끼리 견주게 되므로 끄고 시작한다."""
from __future__ import annotations

from collections.abc import Iterator

import pytest

from foms.core.area import one_job


@pytest.fixture(autouse=True)
def _old_names_stay_old(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.delenv("FOMS_NEW_AREAS", raising=False)
    with one_job():  # 앞서 고른 쪽을 기억하고 있을 수 있어 새 작업으로 연다
        yield
