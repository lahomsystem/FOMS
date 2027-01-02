"""구역마다 새 코드가 옛 코드와 똑같이 도는지 견주는 시험이 함께 쓰는 준비물."""
from __future__ import annotations

import pytest

from foms.platform import area_return


@pytest.fixture(autouse=True)
def count_no_failures(monkeypatch: pytest.MonkeyPatch) -> None:
    """오류를 세지 않는다. 세는 일은 새 코드에서만 SQL 을 더 내서, 옛것과 견주는 시험이 갈린다."""
    monkeypatch.setattr(area_return, "note", lambda _error: None)
