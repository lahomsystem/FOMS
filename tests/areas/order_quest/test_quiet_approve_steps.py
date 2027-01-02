"""승인 앞뒤 판정 두 가지를 옛 코드와 새 코드에 같은 값으로 물어 본다."""

from __future__ import annotations

import copy
import datetime
from typing import Any

import pytest

from foms.api import quest as old
from foms.areas.order_quest.service import approve_steps as new


@pytest.mark.parametrize("quests", [
    ["글", {"status": "COMPLETED", "stage": "MEASURE"}], [None], [7, {"status": "OPEN"}]])
def test_quest_that_is_not_a_record(quests: list[Any]) -> None:
    for stage in ("RECEIVED", "MEASURE", "DRAWING"):
        sd = {"quests": quests}
        assert new.already_transitioned_into(sd, stage) == old._already_transitioned_into(sd, stage)


class Added:
    """DB 대신 더하려는 줄만 모은다."""

    def __init__(self) -> None:
        self.rows: list[Any] = []

    def add(self, row: Any) -> None:
        self.rows.append(row)


class Number:
    id = 7


@pytest.mark.parametrize("before", [{"status": "OPEN"}, {"status": "DONE", "assignee_approval": {"approved": False}}])
def test_first_assignee_approval(app: Any, before: dict[str, Any]) -> None:
    now = datetime.datetime(2030, 1, 2, 3, 4, 5)
    seen = []
    for code in (old._record_assignee_approval, new.record_assignee_approval):
        db, quest = Added(), copy.deepcopy(before)
        with app.test_request_context("/"):
            answer = code(db, Number(), quest, 3, "홍길동", now, "MEASURE", "실측", "MEASURE", False, "")
        events = [(row.order_id, row.event_type, row.payload, row.created_by_user_id) for row in db.rows]
        seen.append((answer, quest, events))
    assert seen[1] == seen[0]
    assert seen[1][1]["assignee_approval"]["approved"] is True and seen[1][2]
