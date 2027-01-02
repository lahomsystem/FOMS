"""시공을 마칠 때 협력사 희망일을 시공일로 적는 함수가 옛 코드와 새 코드에서 같게 적는지 본다."""

from __future__ import annotations

import copy
from typing import Any

import pytest

from foms.areas.partner_portal.service import schedule_request as new
from foms.services.partners import schedule_request as old


def _wish(date: str = "2026-10-02", time: str = "10:00") -> dict[str, Any]:
    return {"partner_intake": {"requested_construction": {"date": date, "time": time}}}


CASES = {
    "empty_order": {},
    "no_request": {"partner_intake": {}},
    "blank_request": _wish("", ""),
    "time_only": _wish("", "10:00"),
    "bad_date": _wish("다음 주", "10:00"),
    "filled": _wish(),
    "filled_without_time": _wish(time=""),
    "schedule_not_a_dict": {**_wish(), "schedule": "x"},
    "construction_not_a_dict": {**_wish(), "schedule": {"construction": "x", "as_visit": "y"}},
    "time_already_there": {**_wish(), "schedule": {"construction": {"time": "14:00"}}},
    "date_already_there": {**_wish(), "schedule": {"construction": {"date": "2026-10-05"}}},
    "item_date_there": {**_wish(), "items": [{"construction_date": "2026-10-05"}]},
}


@pytest.mark.parametrize("case", sorted(CASES))
def test_set_construction_from_wish(case):
    before, after = copy.deepcopy(CASES[case]), copy.deepcopy(CASES[case])
    assert new.set_construction_from_wish(after) == old.set_construction_from_wish(before)
    assert after == before
