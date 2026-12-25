"""출고 설정 시험이 함께 쓰는 준비."""

from __future__ import annotations

import pytest

from foms.services import asset_urls
from tests.areas.ship_assign.conftest import modes, reset_dashboard_cache  # noqa: F401 — 불러오면 쓸 수 있다
from tests.areas.ship_setup.plain_page import page_answer
from tests.areas.shipment import switch_pair
from tests.areas.shipment.switch_pair import SwitchPair


class _Everything(set):
    """무엇을 물어도 들어 있다고 답하는 모음."""

    def __contains__(self, _item: object) -> bool:
        return True


@pytest.fixture(autouse=True)
def _no_build_warning(monkeypatch) -> None:
    """빌드하지 않은 사본에서는 새 파일이 없다는 경고가 처음 한 번만 찍혀 옛것과 달라 보인다. 이미 찍힌 것으로 둔다."""
    monkeypatch.setattr(asset_urls, "_WARNED_MISSING", _Everything())


@pytest.fixture()
def pair(client, monkeypatch, modes) -> SwitchPair:  # noqa: F811 — 위에서 불러온 준비를 받는다
    """옛 코드와 새 코드를 견주는 도구. 화면은 스크립트와 모양을 싣는 자리를 빼고 견준다."""
    monkeypatch.setattr(switch_pair, "answer", page_answer)
    return SwitchPair(client, monkeypatch, modes, "ship_setup")
