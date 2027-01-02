"""보류를 누르는 사이에 주문 보류가 꺼지면 '주문을 찾을 수 없습니다' 로 답하는지 본다."""

from __future__ import annotations

from typing import Any

import pytest

from foms.areas.order_hold.routes import answers
from foms.services.order_hold.schemas import HoldChanged
from tests.areas.order_hold.scene import Scene


def test_order_cannot_be_read_again(scene: Scene, monkeypatch: pytest.MonkeyPatch) -> None:
    scene.make("PRODUCTION")

    def changed_elsewhere(*_args: Any, **_kwargs: Any) -> None:
        monkeypatch.setenv("FOMS_ORDER_HOLD", "0")
        raise HoldChanged("그사이 바뀜")

    monkeypatch.setattr(answers, "put_on_hold", changed_elsewhere)
    answer = scene.hold()
    assert answer.status_code == 404 and answer.get_json()["success"] is False
    assert scene.order.status == "PRODUCTION"
