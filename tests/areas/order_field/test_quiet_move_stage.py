"""상태 칸을 바꿀 때 물류 표시를 닫다가 실패하면 옛 코드와 새 코드가 똑같이 되감고 거절하는지 본다."""

from __future__ import annotations

from typing import Any

import pytest

from foms.api.orders import status_logistics as old_logistics
from foms.areas.order_stage.service import status_logistics as new_logistics
from foms.services.orders.revision import RevisionError
from foms.services.orders.transition_errors import TransitionError
from tests.areas.order_field.test_same_f1a import OVERRIDE, Both, Desk, both

__all__ = ["both"]


@pytest.mark.parametrize("error", [TransitionError, RevisionError])
def test_closing_logistics_fails(both: Both, error: type[Exception]) -> None:
    def story(desk: Desk) -> Any:
        admin = desk.user(team=None, role="ADMIN")
        number = desk.order("PRODUCTION")

        def refuse(*_args: Any, **_kwargs: Any) -> None:
            raise error("물류 표시를 닫지 못했습니다")

        for home in (old_logistics, new_logistics):
            desk.patch.setattr(home, "close_logistics_before_main", refuse)
        return desk.press(admin, number, "status", "CONSTRUCTION", **OVERRIDE)

    (body, status), rows, _ = both(story)
    assert status == 409 and body["success"] is False and body["message"] == "물류 표시를 닫지 못했습니다"
    assert "'status': 'PRODUCTION'" in rows["orders"][0]
