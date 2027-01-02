"""올리는 사이 장 차례가 바뀌면 옛 코드와 새 코드가 똑같이 거절하는지 본다."""

from __future__ import annotations

import copy
from typing import Any

import pytest

from tests.areas.drawing_pen.test_same_save import SIDES, _far_order_numbers, _run  # noqa: F401
from tests.support.drawing_fix_transfer_seed import quiet, team  # noqa: F401  준비물


def _turned(routes: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    """잠그고 읽은 주문의 도면 차례를 뒤집는다. 판 번호는 그대로다."""
    lock = routes.lock_order_row

    def locked(db: Any, order_id: int) -> Any:
        row = lock(db, order_id)
        doc = copy.deepcopy(row.structured_data)
        doc["drawing_current_files"] = doc["drawing_current_files"][::-1]
        row.structured_data = doc
        return row

    monkeypatch.setattr(routes, "lock_order_row", locked)


def test_sheet_moved_while_uploading(app: Any, monkeypatch: pytest.MonkeyPatch, quiet: Any,  # noqa: F811
                                     team: Any) -> None:  # noqa: F811
    seen = []
    for side in SIDES:
        with monkeypatch.context() as patch:
            _turned(side[0], patch)
            seen.append(_run(app, patch, side, team.drawer, {}))
    assert seen[0] == seen[1]
    assert seen[0]["answer"][0] == 409
    assert seen[0]["answer"][1]["data"]["code"] == "DRAWING_NOT_CURRENT"
