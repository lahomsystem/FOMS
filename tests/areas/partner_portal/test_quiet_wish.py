"""협력사 희망일을 시공일로 적고, 그렇게 적은 날인지 알아보는 함수가 옛 코드와 새 코드에서 같은지 본다."""

from __future__ import annotations

import copy
from types import SimpleNamespace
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


def _filled(day: str) -> dict[str, Any]:
    return {"schedule": {"construction": {new.FROM_WISH_KEY: day}}}


DOCS: list[Any] = [None, "글", {}, {"schedule": "x"}, {"schedule": {"construction": "x"}},
                   _filled("2026-10-01"), _filled("2026-10-09"), _wish(), _wish("2026-10-09"), _wish("다음 주")]
CHANGES = [("", ""), ("", "2026-10-01"), ("", "2026-10-02"), ("2026-10-01", ""), ("2026-10-01", "2026-10-02")]


@pytest.mark.parametrize("stage, kept", [(None, 1), ("PRODUCTION", 1), ("completed", 2), ("COMPLETED", 2)])
def test_wish_kept_after_finish(stage, kept):
    said = []
    for doc in DOCS:
        for before, after in CHANGES:
            order = SimpleNamespace(structured_data=copy.deepcopy(doc), erp_stage_code=stage)
            change = {"from": before, "to": after}
            said.append(new.wish_kept_after_finish(order, change))
            assert said[-1] == old.wish_kept_after_finish(order, change), (doc, change)
    assert said.count(True) == kept
