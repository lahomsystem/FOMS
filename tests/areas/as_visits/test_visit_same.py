"""AS 방문일 · 시작 · 완료 · 되돌리기 · 취소 · 방문 없이 종료 주소를 옛 코드와 새 코드로 견준다."""

from __future__ import annotations

import pytest

from tests.areas.as_visits.register_pair import FINISH, START, add_order, press
from tests.areas.as_visits.visit_pair import (
    ask,
    broken,
    pair,  # noqa: F401 — pytest 가 이름으로 찾는 준비
    staff,  # noqa: F401 — pytest 가 이름으로 찾는 준비
)

OPEN = press("register", as_content="문이 안 닫힘")
VISIT = {"visit_date": "2026-04-10", "visit_time": "14:00"}
BEGIN = {"reason": "방문", "description": "문짝 조정"}
WORK = {"schedule_as_cycle": ("schedule", VISIT), "unschedule_as_cycle": ("schedule", {"visit_date": ""}),
        "start_as_cycle": ("start", BEGIN), "complete_as_cycle": ("complete", {"note": "고침"}),
        "reopen_as_cycle": ("reopen", {"reason": "다시 고장"}), "cancel_as_cycle": ("cancel", {"reason": "잘못 접수"}),
        "close_as_without_visit": ("close-no-visit", {"reason": "전화로 해결"})}
PATHS = ["schedule", "start", "complete", "reopen", "cancel", "close-no-visit"]
FULL = {**VISIT, **BEGIN, "note": "고침"}


@pytest.mark.parametrize("path", PATHS)
@pytest.mark.parametrize("before", [(), (OPEN,), (OPEN, START), (OPEN, *FINISH)], ids=["없음", "접수", "진행", "완료"])
def test_every_button_at_every_stage(pair, staff, path, before):  # noqa: F811 — pytest 준비를 받는다
    add_order()
    left = pair(staff["office"], *before, ask(path, **FULL))
    if left.status == 200:
        order = [call[0] for call in left.journal]
        assert order.index("_audit_as") < order.index("_invalidate_shipment_asrec_caches") == len(order) - 1
        assert order[-2] == "저장"
    else:
        assert left.status in (400, 409) and not left.calls("_audit_as")


@pytest.mark.parametrize("path", PATHS)
def test_empty_request_missing_order_and_wrong_case(pair, staff, path):  # noqa: F811 — pytest 준비를 받는다
    add_order()
    left = pair(staff["office"], ask(path, order_id=9, **FULL), OPEN, ask(path, cycle_id="없음", **FULL), ask(path))
    assert left.answers[1][0] == 404


@pytest.mark.parametrize("path", PATHS)
@pytest.mark.parametrize("who", ["drawing", "installer", "admin"])
def test_other_people(pair, staff, path, who):  # noqa: F811 — pytest 준비를 받는다
    add_order()
    pair(staff["office"], OPEN)
    left = pair(staff[who], ask(path, **FULL))
    if path in ("cancel", "close-no-visit"):
        assert left.status == (200 if who == "admin" else 403)


@pytest.mark.parametrize("path", ["cancel", "close-no-visit"])
@pytest.mark.parametrize(("reason", "status"), [("  ", 400), ("가" * 500, 200), ("가" * 501, 400), (7, 200)],
                         ids=["빈칸", "500자", "501자", "숫자"])
def test_reason_rules(pair, staff, path, reason, status):  # noqa: F811 — pytest 준비를 받는다
    add_order()
    assert pair(staff["office"], OPEN, ask(path, reason=reason)).status == status


def test_visit_date_is_set_then_cleared(pair, staff):  # noqa: F811 — pytest 준비를 받는다
    add_order()
    left = pair(staff["office"], OPEN, ask("schedule", **VISIT), ask("schedule", visit_date="", reason="연기"),
                ask("schedule", visit_date="내일"))
    assert [status for status, _ in left.answers[2:]] == [200, 200, 400]


@pytest.mark.parametrize("path", PATHS)
def test_same_request_twice(pair, staff, path):  # noqa: F811 — pytest 준비를 받는다
    add_order()
    before = (OPEN, *FINISH) if path == "reopen" else (OPEN,)
    again = ask(path, key="k", **FULL)
    left = pair(staff["office"], *before, again, again)
    assert left.answers[-1][0] == left.answers[-2][0]


@pytest.mark.parametrize("name", WORK)
@pytest.mark.parametrize("err", [ValueError("맞지 않음"), RuntimeError("멈춤")], ids=["409", "500"])
def test_failure_is_rolled_back(pair, staff, name, err):  # noqa: F811 — pytest 준비를 받는다
    add_order()
    path, data = WORK[name]
    left = pair(staff["office"], OPEN, broken(name, err), ask(path, **data))
    assert left.status == (409 if isinstance(err, ValueError) else 500)
    assert left.journal[-1][0] == "되돌리기" and not left.calls("_audit_as")
