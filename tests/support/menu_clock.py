"""옛 화면과 새 화면을 차례로 열어 쿼리까지 견줄 때, 팀 메뉴 설정을 미리 읽어 둔 것으로 만든다."""
from __future__ import annotations

import pytest

from foms.services.common import menu_choice

_NEVER = 10.0 ** 12


@pytest.fixture(autouse=True)
def menu_settings_stay_read(monkeypatch: pytest.MonkeyPatch) -> None:
    """앱은 팀 메뉴 설정을 30초마다 다시 읽는다. 그때가 한쪽에만 걸리면 쿼리 수가 달라지므로 시험 동안 읽지 않게 한다."""
    monkeypatch.setattr(menu_choice, "_TTL_SEC", _NEVER)
    monkeypatch.setattr(menu_choice, "_STATE", (_NEVER, {}, 0))
