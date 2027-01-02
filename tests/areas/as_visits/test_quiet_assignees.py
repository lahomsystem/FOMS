"""접수 뒤 시공자를 바꾼 기록을 옛 코드와 견준다."""
from __future__ import annotations

import copy

import pytest

from foms.areas.as_visits.service.assignees import note_assign_on_change as new_note
from foms.services.orders.as_assignees import note_assign_on_change as old_note
from foms.services.orders.as_cycle_status import AS_COMPLETED

OLD_SD = {"shipment": {"construction_workers": ["홍길동"], "main_installers": ["홍길동"]}}


@pytest.mark.parametrize("current, transitions", [
    ("c1", []),
    ("c1", [{"to": AS_COMPLETED}]),
    ("c9", []),
    (None, []),
])
def test_worker_change_after_registration(current, transitions):
    new_sd = {"shipment": {"construction_workers": ["이영희"], "main_installers": ["홍길동"]},
              "as_lifecycle": {"current_cycle_id": current,
                               "cycles": [{"cycle_id": "c1", "transitions": transitions}]}}
    said = []
    for note in (old_note, new_note):
        after = copy.deepcopy(new_sd)
        wrote = note(OLD_SD, after, at="2027-01-02T09:00:00", by_id=1, by="김철수", via="shipment")
        said.append((wrote, after))
    assert said[1] == said[0]
    assert said[0][0] is (current == "c1" and not transitions)
