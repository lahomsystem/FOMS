"""구역마다 새 코드가 옛 코드와 똑같이 도는지 견주는 시험이 함께 쓰는 준비물."""
from __future__ import annotations

import pytest

from app import app
from foms.platform import area_return


@pytest.fixture(autouse=True)
def count_no_failures(monkeypatch: pytest.MonkeyPatch) -> None:
    """오류를 세지 않고, 화면 오류를 알리는 스크립트도 싣지 않는다. 둘 다 새 코드에만 있어서 옛것과 견주는 시험이 갈린다."""
    monkeypatch.setattr(area_return, "note", lambda _error: None)
    monkeypatch.setitem(app.jinja_env.globals, "counts_screen_errors", lambda: False)
