"""AS 기록 글과 한 건의 상태를 읽는 새 함수가 옛 함수와 같은 답을 내는지 본다."""

from __future__ import annotations

import copy
import itertools

import pytest

from foms.areas.as_visits.service import axis, log_view, round_visit, status
from foms.services.orders import as_axis_read as old_axis
from foms.services.orders import as_cycle_status as old_status
from foms.services.orders import as_log as old_log
from foms.services.orders import as_round_visit as old_round


def _entry(name: str, ts: str | None, kind: str = "memo", **more) -> dict:
    return {"id": name, "type": kind, "ts": ts, "text": f"글 {name}", "by": "홍길동", **more}


EARLY = "2026-12-01T09:00:00"
LATE = "2026-12-03T09:00:00"
LOGS = {
    "없음": None,
    "빈 목록": [],
    "목록이 아님": {"id": "x"},
    "사전이 아닌 줄": ["글", None, _entry("a", EARLY)],
    "접수 하나": [_entry("r", EARLY, "reception"), _entry("a", LATE)],
    "접수 둘": [_entry("r1", LATE, "reception"), _entry("a", EARLY), _entry("r2", EARLY, "reception")],
    "지운 접수 뒤 접수": [_entry("r1", EARLY, "reception", deleted=True), _entry("r2", LATE, "reception")],
    "지운 줄": [_entry("a", EARLY, deleted=True), _entry("b", LATE, deleted=False), _entry("c", LATE, deleted="예")],
    "모두 지움": [_entry("a", EARLY, deleted=True)],
    "옛 글에서 옮긴 줄": [_entry("l1", EARLY, legacy=True), _entry("a", LATE), _entry("l2", None, "reception", legacy=True)],
    "참이 아닌 옛 글 표시": [_entry("a", EARLY, legacy="예"), _entry("b", EARLY, legacy=1)],
    "지운 옛 글": [_entry("l", EARLY, legacy=True, deleted=True), _entry("a", LATE)],
    "같은 시각": [_entry(str(n), EARLY) for n in range(12)],
    "시각 없음": [_entry("a", None), _entry("b", LATE), _entry("c", ""), _entry("d", None)],
    "뒤섞인 차례": [_entry("b", LATE), _entry("a", EARLY), _entry("c", "2026-12-02T09:00:00")],
    "꼭 여덟": [_entry(str(n), f"2026-12-{n + 1:02d}T09:00:00") for n in range(8)],
}


@pytest.mark.parametrize("limit", [0, 2, 8])
@pytest.mark.parametrize("name", LOGS)
@pytest.mark.parametrize("sanitized", [None, ("<p>정리한 글</p>", None)])
def test_timeline_is_the_same(name, limit, sanitized):
    sd = {"shipment": {"as_log": LOGS[name], "as_content": "<p>처음 글</p>", "as_content_2": "<p>둘째 글</p>"}}
    before = copy.deepcopy(sd)
    want = old_log.build_as_timeline_view(copy.deepcopy(sd), recent_limit=limit, sanitized=sanitized)
    assert log_view.build_as_timeline_view(sd, recent_limit=limit, sanitized=sanitized) == want
    assert sd == before


@pytest.mark.parametrize("count", [7, 8, 9, 10])
def test_how_many_lines_show_when_not_asked(count):
    sd = {"shipment": {"as_log": [_entry(str(n), f"2026-12-{n + 1:02d}T09:00:00") for n in range(count)]}}
    assert log_view.build_as_timeline_view(sd) == old_log.build_as_timeline_view(sd)


@pytest.mark.parametrize("sd", [None, {}, {"shipment": None}, {"shipment": {}}])
def test_timeline_of_an_order_without_as(sd):
    assert log_view.build_as_timeline_view(sd) == old_log.build_as_timeline_view(sd)


TRANSITIONS = [
    None,
    [],
    "글",
    ["글"],
    [{}],
    [{"to": None}],
    [{"to": "모르는 상태"}],
    [{"to": " COMPLETED "}],
    [{"to": "RECEIVED"}, {"to": "IN_PROGRESS"}],
    [{"to": "IN_PROGRESS"}, {"to": "COMPLETED"}],
    [{"to": "COMPLETED"}, {"to": "모르는 상태"}],
    [{"to": "NONE"}],
    [{"to": "COMPLETED"}, None],
    [{"to": 5}],
    {"to": "COMPLETED"},
    5,
]


@pytest.mark.parametrize("transitions", TRANSITIONS)
def test_state_of_one_visit_is_the_same(transitions):
    cycle = {"cycle_id": "c1", "transitions": transitions}
    assert status.cycle_status(cycle) == old_status.cycle_status(cycle)
    lifecycle = {"current_cycle_id": "c1", "cycles": [{"cycle_id": "c0"}, cycle]}
    assert axis.current_cycle_status(lifecycle) == old_axis.current_cycle_status(lifecycle)


def test_state_without_a_visit():
    assert status.cycle_status(None) == old_status.cycle_status(None) == "NONE"
    for lifecycle in ({}, {"current_cycle_id": "c9", "cycles": [{"cycle_id": "c1"}]}):
        assert axis.current_cycle_status(lifecycle) is old_axis.current_cycle_status(lifecycle) is None


CURRENT = [None, "", "c1", "c2", "c9"]
CYCLES = [None, "글", [], ["글", {"cycle_id": "c1"}], [{"cycle_id": "c1", "n": 1}, {"cycle_id": "c2"}, {"cycle_id": "c1", "n": 2}]]
CYCLES += [{"cycle_id": "c1"}, [{"cycle_id": None}, {"cycle_id": ""}], [None, {"cycle_id": "c2", "transitions": [{"to": "COMPLETED"}]}]]


@pytest.mark.parametrize(("current", "cycles"), itertools.product(CURRENT, CYCLES))
def test_current_visit_is_the_same(current, cycles):
    sd = {"as_lifecycle": {"current_cycle_id": current, "cycles": cycles}}
    assert round_visit.current_cycle(sd) == old_round.current_cycle(sd) == old_status.current_cycle(sd)
    assert status.current_cycle(sd) == old_status.current_cycle(sd)
    lifecycle = sd["as_lifecycle"]
    assert axis.current_cycle_status(lifecycle) == old_axis.current_cycle_status(lifecycle)


@pytest.mark.parametrize("sd", [{}, {"as_lifecycle": None}, {"as_lifecycle": "글"}])
def test_no_current_visit(sd):
    assert round_visit.current_cycle(sd) is old_round.current_cycle(sd) is None
