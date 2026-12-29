"""설치 시공비 — 다시 접수하거나 다음 날을 잡아 'AS 방문일' 칸에서 사라진 지난 AS 방문도 정산에 남는다.

사장님 12-29 "AS 전담 시공 기사 외 일반 시공 기사가 AS 처리 한 건 시공비 지급이 돼야 해". 이름 · 주소 · 단가는 꾸민 것이다.
"""
from __future__ import annotations

import copy
from types import SimpleNamespace

import pytest
from sqlalchemy.orm.attributes import flag_modified

from db import db_session
from foms.services.installer_pay import month_view as mv
from foms.services.installer_pay.as_cases import case_for
from foms.services.installer_pay.line_types import REASON_AS_CHECK, AsCase, AsConfirm
from foms.services.installer_pay.lines import build_lines
from foms.services.installer_pay.order_input import order_from_structured
from foms.services.orders.as_done_visits import DoneVisit, done_visits
from models import Order, OrderScheduleDate
from tests.domains._installer_pay_support import AS_DAY, CONFIG, M, ROSTER, _as_order, calc

BUILT, VISIT, CLOSED, NEXT = "2026-11-28", "2026-12-17", "2026-12-22", "2026-12-30"


def _plan(day):
    return {"command": "AS_SCHEDULE", "to": "RECEIVED", "payload": {"visit_date": day}}


def _done():
    return {"command": "AS_COMPLETE", "to": "COMPLETED", "payload": {}}


def _cycle(cid, *transitions, **kw):
    return {"cycle_id": cid, "transitions": [{"command": "AS_REGISTER", "to": "RECEIVED", "payload": {}}, *transitions],
            **kw}


def _first(**kw):
    """방문일을 잡고 끝낸 첫 AS — 세 분이 맡았고 완료는 한 분이 눌렀다."""
    return _cycle("c1", _plan(VISIT), _done(), **{
        "completed_date": CLOSED, "assignees": [{"names": ["박삼", "김일", "이이"], "at": "2026-12-16T00:00:00"}], **kw})


def _log(kind, by, ts, cid="c1", round_no=1, **kw):
    return {"id": f"{kind}-{by}-{ts}", "type": kind, "by": by, "ts": ts, "cycle_id": cid, "round": round_no, **kw}


def _sd(*cycles, slot=None, log=(), now=(), **shipment):
    return {"items": [{"uid": "a", "product_name": "붙박이장", "spec_width": "1200", "construction_date": BUILT}],
            "schedule": {"construction": {"date": BUILT}, "as_visit": {"date": slot}},
            "shipment": {"construction_workers": list(now), "main_installers": ["김일"], "as_log": list(log), **shipment},
            "as_lifecycle": {"current_cycle_id": cycles[-1]["cycle_id"], "cycles": list(cycles)}}


def _lines(sd, status="AS_RECEIVED", confirms=()):
    names = sd["shipment"]["construction_workers"]
    order = order_from_structured(9, sd, status=status, units_of=lambda item: 5, workers_of=lambda item: (["김일"], True),
                                  as_workers=names)
    out = build_lines(M, [order], roster=ROSTER, config=CONFIG, as_confirms=list(confirms))
    return sorted((ln.day, ln.worker, ln.amount, ln.confirmed) for ln in out.as_lines), out


# ── 지난 방문 찾기 ─────────────────────────────────────
def test_finished_visit_stays_after_the_order_is_received_again():
    """다시 접수해 방문일 칸과 기사 칸이 비어도 다녀온 세 분의 줄이 방문한 날에 선다."""
    got, out = _lines(_sd(_first(), _cycle("c2")))
    assert got == [(VISIT, "김일", 0, False), (VISIT, "박삼", 0, False), (VISIT, "이이", 0, False)]
    assert {ln.checks for ln in out.as_lines} == {(REASON_AS_CHECK,)}
    assert {ln.case.cycle_id for ln in out.as_lines} == {"c1"}


def test_open_first_visit_is_not_counted_twice():
    """대조군: 다시 접수하기 전에는 방문일 칸의 줄만 선다."""
    got, _ = _lines(_sd(_first(), slot=VISIT, now=("박삼",)), status="AS_COMPLETED")
    assert got == [(VISIT, "박삼", 0, False)]


def test_finished_visit_stays_when_the_new_reception_is_cancelled():
    """다시 접수했다가 취소하면 끝난 건이 지금 건으로 돌아오지만 방문일 칸은 빈 채다 — 그래도 다녀온 줄은 남는다."""
    got, out = _lines(_sd(_first(assignees=[]), now=("박삼", "이이")), status="AS_COMPLETED")
    assert got == [(VISIT, "박삼", 0, False), (VISIT, "이이", 0, False)]
    assert {ln.case.cycle_id for ln in out.as_lines} == {"c1"}
    assert _lines(_sd(_first(), now=("박삼",), sales_delivery=True), status="AS_COMPLETED")[0] == []
    assert _lines(_sd(_cycle("c1", _done(), completed_date=CLOSED), now=("박삼",)), status="AS_COMPLETED")[0] == []


def test_visit_without_a_planned_day_uses_the_day_the_installer_closed_it():
    log = [_log("completion", "이이", "2026-12-22T05:00:00")]
    cycle = _cycle("c1", _done(), completed_date=CLOSED)
    assert done_visits(_sd(cycle, _cycle("c2"), log=log)) == (DoneVisit(CLOSED, ("이이",), "c1"),)


@pytest.mark.parametrize("cycle, following", [
    (_cycle("c1", _done(), completed_date=CLOSED), {}),                       # 사무실이 날짜만 적어 닫았다
    (_first(no_visit={"reason": "전화로 해결"}), {}),                           # 방문 없이 종료
    (_first(), {"pre_register": {"sales_delivery": {"as_sales_delivery_method": "택배"}}}),   # 영업이 물건만 전했다
    (_first(classification={"sales_delivery": True}), {}),
    (_cycle("c1", _plan(VISIT)), {}),                                         # 안 끝난 건
    (_cycle("c1", _plan(NEXT), _done(), completed_date=CLOSED), {}),          # 방문일이 오기 전에 닫았다
])
def test_rounds_without_a_real_visit_make_no_line(cycle, following):
    assert done_visits(_sd(cycle, _cycle("c2", **following))) == ()


def test_delivery_in_a_later_round_does_not_hide_the_first_visit():
    """첫 AS 는 기사님이 다녀왔고 두 번째 AS 만 영업 전달이면 첫 방문은 남는다."""
    got, _ = _lines(_sd(_first(assignees=[]), _cycle("c2", pre_register={"construction_workers": {"before": ["이이"]}}),
                        sales_delivery=True))
    assert got == [(VISIT, "이이", 0, False)]


def test_unfinished_visit_stays_when_the_next_day_is_planned():
    """미결로 끝난 첫 방문은 그날 간 분 앞으로, 다시 잡은 날은 지금 기사 칸 앞으로 선다."""
    log = [_log("completion", "이이", "2026-12-17T15:00:31"), _log("verdict", "이이", "2026-12-17T15:00:31", verdict="unresolved")]
    sd = _sd(_cycle("c1", _plan("2026-12-24"), _plan(VISIT)), slot=NEXT, log=log, now=("박삼", "이이"))
    got, _ = _lines(sd)
    assert got == [(VISIT, "이이", 0, False), (NEXT, "박삼", 0, False), (NEXT, "이이", 0, False)]
    sd["schedule"]["as_visit"]["date"] = VISIT   # 아직 다음 날을 안 잡았다 — 칸의 줄만
    assert [d for d, *_ in _lines(sd)[0]] == [VISIT, VISIT]


def test_first_unfinished_visit_people_are_not_added_to_the_last_visit():
    log = [_log("completion", "이이", "2026-12-10T05:00:00"), _log("verdict", "이이", "2026-12-10T05:00:00", verdict="unresolved"),
           _log("completion", "박삼", "2026-12-17T05:00:00", round_no=2)]
    cycle = _cycle("c1", _plan("2026-12-10"), _plan(VISIT), _done(), completed_date=VISIT)
    assert done_visits(_sd(cycle, _cycle("c2"), log=log)) == (
        DoneVisit("2026-12-10", ("이이",), "c1"), DoneVisit(VISIT, ("박삼",), "c1"))
    assert done_visits(_sd(cycle, _cycle("c2"), log=[{**e, "deleted": True} for e in log]))[-1].workers == ()


def test_partner_who_did_not_press_is_kept_when_only_the_worker_cell_remains():
    """맡은 기사 이력이 없으면 다시 접수하기 전 기사 칸의 두 분과 완료를 누른 분을 함께 본다."""
    log = [_log("completion", "이이", "2026-12-17T05:00:00")]
    later = _cycle("c2", pre_register={"construction_workers": {"before": ["김일", "이이"]}})
    assert done_visits(_sd(_first(assignees=[]), later, log=log)) == (DoneVisit(VISIT, ("김일", "이이"), "c1"),)


# ── 확정 · 시공 잘못 · AS 전담 ──────────────────────────
def test_amount_set_on_the_past_visit_closes_only_that_line():
    confirm = AsConfirm(day=VISIT, order_id=9, slot_worker="이이", worker="이이", amount=50_000, entry_id=1)
    got, _ = _lines(_sd(_first(), _cycle("c2")), confirms=[confirm])
    assert got == [(VISIT, "김일", 0, False), (VISIT, "박삼", 0, False), (VISIT, "이이", 50_000, True)]


def test_past_visit_keeps_its_own_fault_and_the_salaried_rule():
    """시공 잘못 건에 본 시공자가 나갔으면 0원, 월급 AS 기사님도 지금처럼 0원으로 닫힌다. 단계가 바뀐 뒤에도 같다."""
    first = _first(installer_fault={"value": True}, assignees=[{"names": ["김일", "최에이", "이이"], "at": "2026-12-16"}])
    for status in ("AS_RECEIVED", "CONSTRUCTION"):
        got, _ = _lines(_sd(first, _cycle("c2")), status=status)
        assert got == [(VISIT, "김일", 0, True), (VISIT, "이이", 0, False), (VISIT, "최에이", 0, True)]
    assert _lines(_sd(first, _cycle("c2")), status="CANCELLED")[0] == []


def test_same_day_visits_of_two_rounds_give_one_line_per_person():
    order = _as_order(as_workers=("이이",), as_cases=(AsCase("c1"), AsCase("c2", current=True)),
                      as_done=(DoneVisit(AS_DAY, ("이이", "박삼"), "c1"), DoneVisit(AS_DAY, (), "c1")))
    assert sorted(ln.worker for ln in calc([order]).lines.as_lines) == ["박삼", "이이"]
    assert case_for(order, AS_DAY).cycle_id == "c1"


# ── 달 화면 ────────────────────────────────────────────
def _reader(db, orders, origin_key):
    return {o.id: SimpleNamespace(meters=5_000) for o in orders}


def _month(month):
    people = mv._compute(db_session, month, settings=CONFIG, roster=ROSTER, reader=_reader)[0]
    return sorted((p["worker"], d["day"]) for p in people for d in p["days"] if d["as_lines"])


def test_month_finds_the_order_by_the_past_visit_day(app):
    """11월에 시공한 주문의 12월 AS — 다시 접수한 뒤에도 12월 정산이 그 주문을 찾는다."""
    sd = _sd(_first(), slot=VISIT, now=("이이",))
    order = Order(received_date="2026-11-01", customer_name="가짜고객", phone="010-0000-0000", address="가짜시 가짜로 1",
                  product="붙박이장", status="AS_COMPLETED", manager_name="가짜영업", is_erp_order=True,
                  erp_stage_code="COMPLETED", structured_data=sd)
    db_session.add(order)
    db_session.flush()
    assert _month(M) == [("이이", VISIT)]
    again = copy.deepcopy(sd)
    again["schedule"]["as_visit"]["date"], again["shipment"]["construction_workers"] = None, []
    again["as_lifecycle"]["cycles"].append(_cycle("c2"))
    again["as_lifecycle"]["current_cycle_id"] = "c2"
    order.structured_data, order.status = again, "AS_RECEIVED"
    flag_modified(order, "structured_data")
    db_session.flush()
    kinds = {(r.kind, r.date) for r in db_session.query(OrderScheduleDate).filter_by(order_id=order.id)}
    assert ("as_done", VISIT) in kinds and not any(k == "as_visit" for k, _ in kinds)
    assert _month(M) == [("김일", VISIT), ("박삼", VISIT), ("이이", VISIT)]
    assert _month("2026-11") == []
