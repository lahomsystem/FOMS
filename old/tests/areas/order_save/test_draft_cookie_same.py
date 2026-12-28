"""지금 고치는 임시 저장을 브라우저에 적어 두는 새 코드가 옛 코드와 같은 값을 같은 때에 적는지 나란히 돌려 본다."""

from __future__ import annotations

import random
from types import ModuleType
from typing import Any

import pytest
from flask import Flask, session

from foms.api.orders import draft_session as old
from foms.areas.order_save.service import draft_cookie as new

DEEDS = ("use_draft", "hold_current_draft", "forget_draft")
#: 이미 적혀 있던 모습. 번호가 글자로 적혀 있거나 겹쳐 있어도 두 코드가 같아야 한다.
KEPT: tuple[dict[str, Any], ...] = (
    {}, {"erp_draft_order_id": 7}, {"erp_draft_order_id": "7", "erp_waiting_draft_ids": ["3", 4]},
    {"erp_draft_order_id": 0, "erp_waiting_draft_ids": []}, {"erp_waiting_draft_ids": [5, 5, 0, -1, 2, 9, 8]}, {"user_id": 1})


def _walk(module: ModuleType, app: Flask, kept: dict[str, Any], deeds: list[tuple[str, int]]) -> list[Any]:
    """차례대로 하고, 할 때마다 적힌 값과 쿠키를 다시 보내야 하는지를 적는다."""
    seen: list[Any] = []
    with app.test_request_context():
        session.update(kept)
        for deed, order_id in deeds:
            session.modified = False
            getattr(module, deed)(*(() if deed == "hold_current_draft" else (order_id,)))
            seen.append((dict(session), session.modified, module.current_draft_id(), module.known_draft_ids()))
    return seen


@pytest.mark.parametrize("seed", range(40))
def test_the_browser_remembers_the_same_drafts(app: Flask, seed: int) -> None:
    dice = random.Random(seed)
    for kept in KEPT:
        deeds = [(dice.choice(DEEDS), dice.randint(0, 9)) for _ in range(12)]
        assert _walk(new, app, kept, deeds) == _walk(old, app, kept, deeds), (kept, deeds)
