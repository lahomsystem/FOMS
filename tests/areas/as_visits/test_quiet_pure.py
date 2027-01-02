"""AS 의 순수 셈을 옛 자리와 새 자리에 같은 값으로 물어 같은 답과 같은 바뀜이 나오는지 본다."""

from __future__ import annotations

import copy
import datetime
from types import SimpleNamespace
from typing import Any

import pytest

from foms.areas.as_visits.service import assignees, axis, cycle_rules, cycle_run, cycle_view, late_day
from foms.services.orders import as_assignees, as_axis_read, as_cycle_service, as_cycle_view, as_late_day

NOW = datetime.datetime(2026, 4, 8, 3, 0, 0)


def both(old: Any, new: Any, *args: Any, **given: Any) -> Any:
    """같은 값의 사본을 하나씩 건네고, 답과 바뀐 인자가 같은지 본다."""
    left, right = copy.deepcopy((args, given)), copy.deepcopy((args, given))
    want = old(*left[0], **left[1])
    got = new(*right[0], **right[1])
    assert got == want
    assert right == left
    return want


def order(status: Any = None, sd: Any = None, stage: str = "") -> SimpleNamespace:
    return SimpleNamespace(status=status, structured_data=sd, erp_stage_code=stage)


def case(cycle_id: str, to: str = "RECEIVED", **more: Any) -> dict[str, Any]:
    return {"cycle_id": cycle_id, "opened_at": "2026-04-01T01:00:00", "transitions": [{"to": to}], **more}


def book(current: str, *cycles: dict[str, Any], **shipment: Any) -> dict[str, Any]:
    return {"as_lifecycle": {"current_cycle_id": current, "cycles": list(cycles)}, "shipment": dict(shipment)}


STATUS_ORDERS = {
    "접수": order("AS_RECEIVED"), "처리": order("AS"), "완료": order("AS_COMPLETED"), "본 흐름": order("IN_PROGRESS"),
    "빈 글": order(""), "없음": order(None), "공백": order(" AS "),
    "접수 글인데 건은 끝남": order("AS_RECEIVED", book("c1", case("c1", "COMPLETED"))),
    "완료 글인데 건은 열림": order("AS_COMPLETED", book("c1", case("c1", "IN_PROGRESS"))),
}


@pytest.mark.parametrize("name", STATUS_ORDERS)
def test_open_as_status_text(name):
    found = STATUS_ORDERS[name]
    both(as_axis_read.open_as_status_text, axis.open_as_status_text, found)


def changed(before: list[str], after: list[str], **sd: Any) -> tuple[dict[str, Any], dict[str, Any]]:
    new_sd = {"shipment": {"construction_workers": after, **sd.pop("shipment", {})}, **sd}
    return {"shipment": {"construction_workers": before}}, new_sd


MAIN = {"main_installers": ["홍길동"]}
OPEN_BOOK = {"current_cycle_id": "c1", "cycles": [case("c1")]}
ASSIGN = {
    "본 시공자 칸 없음": changed(["홍길동"], ["김철수"], as_lifecycle=OPEN_BOOK),
    "건 기록 없음": changed(["홍길동"], ["김철수"], shipment=MAIN),
    "지금 건 없음": changed(["홍길동"], ["김철수"], shipment=MAIN, as_lifecycle={"cycles": [case("c1")]}),
    "지금 건 번호가 어긋남": changed(["홍길동"], ["김철수"], shipment=MAIN,
                           as_lifecycle={"current_cycle_id": "c9", "cycles": [case("c1")]}),
    "끝난 건": changed(["홍길동"], ["김철수"], shipment=MAIN,
                    as_lifecycle={"current_cycle_id": "c1", "cycles": [case("c1", "COMPLETED")]}),
    "열린 건에 적는다": changed(["홍길동"], ["김철수", "이영희"], shipment=MAIN, as_lifecycle=OPEN_BOOK),
    "기사를 비움": changed(["홍길동"], [], shipment=MAIN, as_lifecycle=OPEN_BOOK),
    "그대로": changed(["홍길동"], ["홍길동"], shipment=MAIN, as_lifecycle=OPEN_BOOK),
}


@pytest.mark.parametrize("name", ASSIGN)
def test_note_assign_on_change(name):
    old_sd, new_sd = ASSIGN[name]
    both(as_assignees.note_assign_on_change, assignees.note_assign_on_change, old_sd, new_sd,
         at="2026-04-08T03:00:00", by_id=1, by="이영희", via="shipment")


@pytest.mark.parametrize("sd", [{}, None, {"as_lifecycle": {"cycles": []}}, book("c1", case("c1"), case("c2"))])
def test_assignee_names_of_a_case_that_is_not_listed(sd):
    got = both(as_assignees.cycle_assignee_names, assignees.cycle_assignee_names, sd, {"cycle_id": "c9"})
    assert got == []


@pytest.mark.parametrize("sd", [None, "글", {}, {"as_lifecycle": {}}, book("c1", case("c1")), book("c9", case("c1"))])
def test_current_case_view(sd):
    both(as_cycle_service.project_current_as_cycle, cycle_rules.project_current_as_cycle, order("AS", sd))


BRIDGE = {
    "지금 건이 있음": book("c1", case("c1")),
    "끝난 건만 있음": {"as_lifecycle": {"cycles": [case("c1", "COMPLETED")]}},
}


@pytest.mark.parametrize("name", BRIDGE)
def test_old_order_is_not_opened_again(name):
    got = both(as_cycle_service._open_legacy_bridge_cycle, cycle_run._open_legacy_bridge_cycle,
               BRIDGE[name], order("AS_RECEIVED"), actor_user_id=1, now=NOW)
    assert got is False


@pytest.mark.parametrize("billing", [None, "7000", [], {"amount": 7000, "confirmed": True}])
def test_resync_completed_billing(billing):
    sd = book("c1", case("c1", "COMPLETED", billing_snapshot={"amount": 1}), as_billing=billing)
    both(as_cycle_service.resync_completed_cycle_billing, cycle_run.resync_completed_cycle_billing, sd)


CASES = (case("c1", "COMPLETED", completed_date="2026-04-02"), case("c2"))
SUMMARIES = {
    "기록 없음": {},
    "지금 건 없음": {"as_lifecycle": {"cycles": list(CASES)}},
    "지금 건 번호가 어긋남": book("c9", *CASES),
    "첫 건이 지금 건": book("c1", *CASES),
    "둘째 건이 지금 건": book("c2", *CASES),
    "끝난 한 건": book("c1", CASES[0]),
}


@pytest.mark.parametrize("name", SUMMARIES)
@pytest.mark.parametrize("which", ["previous_cycle_summary", "last_closed_cycle_summary"])
def test_past_case_summary(which, name):
    both(getattr(as_cycle_view, which), getattr(cycle_view, which), SUMMARIES[name])


def built(status: str = "AS_RECEIVED", stage: str = "CS", cycles: Any = None, **sd: Any) -> SimpleNamespace:
    doc = {**book("c1", *(cycles or [case("c1")]), main_installers=["홍길동"]), **sd}
    return order(status, doc, stage)


LATE = {
    "뒤 날이 AS 가는 날": built(),
    "AS 상태 아님": built(status="IN_PROGRESS"),
    "본 흐름이 열림": built(stage="CONSTRUCTION"),
    "본 시공자 칸 없음": order("AS_RECEIVED", book("c1", case("c1")), "CS"),
    "AS 방문일이 다른 날": built(schedule={"as_visit": {"date": "2026-04-20"}}),
    "AS 방문일이 그날": built(schedule={"as_visit": {"date": "2026-04-10"}}),
    "먼저 끝난 AS": built(cycles=[case("c1", "COMPLETED", completed_date="2026-04-02")]),
    "그날이 재시공 가는 날": built(remake={"cycles": [
        {"cycle_id": "r1", "status": "RECEIVED", "visit": {"date": "2026-04-10"}}]}),
}


@pytest.mark.parametrize("cons_days", [[], ["2026-04-01"], ["2026-03-20", "2026-04-10"]])
@pytest.mark.parametrize("name", LATE)
def test_days_moved_to_as_visit(name, cons_days):
    both(as_late_day.split_late_as_days, late_day.split_late_as_days, LATE[name], cons_days, ["2026-04-15"])
