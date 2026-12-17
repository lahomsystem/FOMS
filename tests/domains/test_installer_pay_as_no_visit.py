"""설치 시공비 — 방문 없이 종료한 AS 건은 AS 줄 · 날 · 운임에서 빠진다(방문일은 기록으로만 남는다).

단가 · 이름은 꾸민 것이다(저장소 공개).
"""
from __future__ import annotations

from foms.services.installer_pay.as_cases import as_cases_from_structured, case_for, no_visit_day
from foms.services.installer_pay.lines import AsConfirm
from foms.services.installer_pay.line_types import AsCase
from tests.domains._installer_pay_support import AS_DAY, M, _as_order, calc, od

OTHER_DAY = "2026-12-12"


def _case(**kw):
    base = dict(cycle_id="c1", visit_date=AS_DAY, billing="free", current=True)
    base.update(kw)
    return AsCase(**base)


def _cycle(cid, visit, **kw):
    tr = [{"command": "AS_SCHEDULE", "payload": {"visit_date": visit}}] if visit else []
    return {"cycle_id": cid, "transitions": tr, **kw}


def test_no_visit_case_is_read_from_cycle():
    sd = {"as_lifecycle": {"current_cycle_id": "c2", "cycles": [
        _cycle("c1", OTHER_DAY, no_visit={"reason": "방문 없이 종료 — 가짜", "at": "2026-12-11T01:00:00", "by": 1}),
        _cycle("c2", AS_DAY)]}}
    old, now = as_cases_from_structured(sd, "AS_RECEIVED")
    assert (old.no_visit, now.no_visit) == (True, False)


def test_no_visit_day_follows_the_case_of_that_day():
    old = _case(cycle_id="c1", visit_date=OTHER_DAY, current=False, no_visit=True)
    now = _case(cycle_id="c2", visit_date=AS_DAY)
    order = od(9, status="AS_COMPLETED", as_cases=(old, now))
    assert case_for(order, OTHER_DAY) is old
    assert no_visit_day(order, OTHER_DAY) and not no_visit_day(order, AS_DAY)
    assert not no_visit_day(None, AS_DAY) and not no_visit_day(od(9, status="AS"), AS_DAY)


def test_no_visit_case_makes_no_as_line_day_or_visit():
    control = calc([_as_order(as_workers=("이이",), as_cases=(_case(),))])
    assert [ln.worker for ln in control.lines.as_lines] == ["이이"]
    assert any(d.worker == "이이" and d.day == AS_DAY for d in control.days)   # 대조군: 방문이 있으면 날에 든다

    got = calc([_as_order(as_workers=("이이",), as_cases=(_case(no_visit=True),))])
    assert got.lines.as_lines == [] and not got.lines.visits
    assert not any(d.worker == "이이" and d.day == AS_DAY for d in got.days)


def test_no_visit_case_drops_confirmed_line_too():
    order = _as_order(as_workers=("이이",), as_cases=(_case(no_visit=True),))
    got = calc([order], as_confirms=[AsConfirm(AS_DAY, 9, "이이", "이이", amount=30_000)])
    assert got.lines.as_lines == [] and not got.lines.visits
    # 대조군: 방문 없이 종료가 아니면 확정한 금액이 그대로 선다.
    keep = calc([_as_order(as_workers=("이이",), as_cases=(_case(),))],
                as_confirms=[AsConfirm(AS_DAY, 9, "이이", "이이", amount=30_000)])
    assert [(ln.worker, ln.amount) for ln in keep.lines.as_lines] == [("이이", 30_000)]


def test_other_visit_of_same_order_is_kept():
    """같은 주문의 다른 방문 건은 그대로 — 방문 없이 종료한 건은 방문일이 다른 지난 건이다."""
    old = _case(cycle_id="c1", visit_date=OTHER_DAY, current=False, no_visit=True)
    now = _case(cycle_id="c2", visit_date=AS_DAY)
    got = calc([_as_order(as_workers=("이이",), as_cases=(old, now))])
    assert [(ln.worker, ln.day, ln.case.cycle_id) for ln in got.lines.as_lines] == [("이이", AS_DAY, "c2")]
    # 지난 건의 방문일에 남아 있던 확정 줄만 빠진다.
    both = calc([_as_order(as_workers=("이이",), as_cases=(old, now))],
                as_confirms=[AsConfirm(OTHER_DAY, 9, "이이", "이이", amount=20_000),
                             AsConfirm(AS_DAY, 9, "이이", "이이", amount=30_000)])
    assert [(ln.day, ln.amount) for ln in both.lines.as_lines] == [(AS_DAY, 30_000)]
    assert M in AS_DAY
