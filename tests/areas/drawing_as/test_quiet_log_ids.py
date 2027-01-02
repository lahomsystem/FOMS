"""AS 도면을 부탁한 기록 줄을 고르는 함수를 옛 코드와 견준다."""
from __future__ import annotations

import pytest

from foms.areas.drawing_as.service.drawing import drawing_request_log_ids as new_ids
from foms.services.orders.as_drawing import AS_DRAWING_KEY
from foms.services.orders.as_drawing import drawing_request_log_ids as old_ids

ROUNDS = [{"request_log_id": "a1"}, {"request_log_id": 7}, {"request_log_id": ""}, {"request_log_id": None},
          {"request_log_id": 0}, {}, "글", None, {"request_log_id": "a1"}]


@pytest.mark.parametrize("sheet", [
    None, {}, [], {AS_DRAWING_KEY: None}, {AS_DRAWING_KEY: "글"}, {AS_DRAWING_KEY: {}},
    {AS_DRAWING_KEY: {"rounds": None}}, {AS_DRAWING_KEY: {"rounds": {}}}, {AS_DRAWING_KEY: {"rounds": ROUNDS}},
])
def test_request_log_ids_are_the_same(sheet):
    assert new_ids(sheet) == old_ids(sheet)
