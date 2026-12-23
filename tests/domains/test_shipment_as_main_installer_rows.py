"""출고 화면 — 본 시공자 칸이 적힌 AS 주문은 원래 시공일을 시공 줄로 두고, AS 줄은 AS 방문일에만(설계서
``docs/specs/2026-12-15-as-main-installer-and-as-pay_SPEC.md`` §2.3, 사장님 "출고 화면엔 안 띄움").

견본: 본 흐름 닫힘(완료) + AS 접수 + 본 시공자 칸 + 시공일 2026-12-14. 방문일이 없으면 12-14 는 시공 줄이고 AS 줄 ·
날짜 단추 AS 수가 없다. 방문일 12-20 이 있으면 그날만 AS 줄이다. 대조군: 본 시공자 칸이 없는 옛 주문은 지금처럼
시공일에도 AS 줄이다. 파이썬 ``row_kind`` 와 SQL ``kind_pair_case`` 가 같은 판정인지도 본다. 이름 · 주소는 지어낸 것.
"""
from __future__ import annotations

import copy
import datetime
import itertools

from sqlalchemy import select
from sqlalchemy.dialects import postgresql, sqlite
from sqlalchemy.orm.attributes import flag_modified

from db import db_session
from foms.services.orders import schedule_row_kind as rk
from foms.services.shipment import main_installers as mi
from foms.services.shipment.tablet_day_sheet import _prepare_entry
from foms.services.shipment_dashboard_display import attach_shipment_row_kinds
from foms.services.shipment_dashboard_helpers import extract_dashboard_target_dates
from foms.services.shipment_read_model import compute_shipment_panel_aggregates
from models import Order, OrderScheduleDate

CONS = "2026-12-14"
VISIT = "2026-12-20"
START, END = datetime.date(2026, 12, 10), datetime.date(2026, 12, 24)
WORKERS = {"가짜본기사": {"name": "가짜본기사", "capacity": 40, "off_dates": []}}
_seq = itertools.count(1)


def _order(*, stage: str = "COMPLETED", status: str = "AS_RECEIVED", cons: str | None = CONS,
           visit: str | None = None, main: object = None) -> int:
    """AS 접수로 시공자 칸이 빈 주문. ``main`` 이 있으면 본 시공자 칸에 그대로 적는다(배열이 아닌 값도 시험한다)."""
    n = next(_seq)
    schedule: dict = {}
    if cons:
        schedule["construction"] = {"date": cons, "time": "오전"}
    if visit:
        schedule["as_visit"] = {"date": visit, "type": "AS"}
    shipment: dict = {"construction_workers": []}
    if main is not None:
        shipment[rk.MAIN_INSTALLERS_KEY] = main
    sd = {
        "parties": {"manager": {"name": "가짜영업"}, "customer": {"name": f"가짜본시공{n}"}},
        "workflow": {"stage": stage},
        "items": [{"product_name": "가짜장", "spec_width": "3000", "quantity": 1}],
        "site": {"address_full": "가짜시 가짜구 본시공로 1"},
        "schedule": schedule,
        "shipment": shipment,
    }
    order = Order(received_date=CONS, customer_name=f"가짜본시공{n}", phone="010-0000-0000", address="가짜시 가짜구",
                  product="가짜장", status=status, manager_name="가짜영업", is_erp_order=True,
                  structured_data=sd, erp_stage_code=stage)
    db_session.add(order)
    db_session.flush()
    have = {(k, str(d)) for k, d in db_session.query(OrderScheduleDate.kind, OrderScheduleDate.date)
            .filter(OrderScheduleDate.order_id == order.id)}
    for kind, day in (("construction", cons), ("as_visit", visit)):
        if day and (kind, day) not in have:
            db_session.add(OrderScheduleDate(order_id=order.id, kind=kind, date=day, source="beta_schedule"))
    db_session.commit()
    return order.id


def _loaded(oid: int) -> Order:
    return db_session.get(Order, oid)


def _kind_on(oid: int, day: str) -> tuple[bool, bool]:
    row = _loaded(oid)
    attach_shipment_row_kinds([row], target_date=day)
    return row.schedule_row_is_as, row.schedule_as_visit_too


def _agg(*oids: int) -> dict:
    return compute_shipment_panel_aggregates([_loaded(o) for o in oids], START, END, WORKERS)


def test_main_key_matches_main_installers_module() -> None:
    assert rk.MAIN_INSTALLERS_KEY == mi.MAIN_INSTALLERS_KEY


def test_no_visit_day_keeps_construction_day_as_construction_row_and_no_as_count(app) -> None:
    oid = _order(main=["가짜본기사"])
    assert extract_dashboard_target_dates(_loaded(oid)) == {CONS}
    assert _kind_on(oid, CONS) == (False, False)  # 시공 줄
    agg = _agg(oid)
    assert agg["as_visit_counts"] == {}  # 날짜 단추 AS 수 0
    assert agg["construction_counts"] == {CONS: 1}  # 표 줄 = 단추 + AS 줄
    assert rk.as_hides_main_flow(_loaded(oid), rk.SHIPMENT_OPEN_STAGE_CODES) is False


def test_visit_day_is_the_only_as_row(app) -> None:
    oid = _order(main=["가짜본기사"], visit=VISIT)
    assert extract_dashboard_target_dates(_loaded(oid)) == {CONS, VISIT}
    assert _kind_on(oid, CONS) == (False, False)
    assert _kind_on(oid, VISIT) == (True, False)
    agg = _agg(oid)
    assert agg["as_visit_counts"] == {VISIT: 1}
    assert agg["construction_counts"] == {CONS: 1}


def test_same_day_visit_is_one_construction_row_with_visit_too(app) -> None:
    oid = _order(main=["가짜본기사"], visit=CONS)
    assert _kind_on(oid, CONS) == (False, True)  # 시공 줄 하나 + "AS 방문도"
    agg = _agg(oid)
    assert agg["as_visit_counts"] == {} and agg["construction_counts"] == {CONS: 1}


def test_old_order_without_main_installers_stays_as_row(app) -> None:
    """대조군: 본 시공자 칸이 없는(또는 빈 · 배열 아닌) 옛 주문은 지금처럼 시공일도 AS 줄이고 시공으로 안 센다."""
    for main in (None, [], ["  "], "가짜본기사"):
        oid = _order(main=main, visit=VISIT)
        assert _kind_on(oid, CONS) == (True, False), main
        assert _kind_on(oid, VISIT) == (True, False), main
        agg = _agg(oid)
        assert agg["as_visit_counts"] == {CONS: 1, VISIT: 1}, main
        assert agg["construction_counts"] == {}, main
        assert rk.as_hides_main_flow(_loaded(oid)) is True, main


def test_python_row_kind_and_sql_kind_pair_case_agree(app) -> None:
    """일정 줄 하나마다 SQL 짝(``kind_pair_case``)이 참 ⇔ 파이썬이 그 종류 줄로 그린다(시공 · AS 화면 단계 묶음)."""
    cases = {
        "plain": _order(stage="CONSTRUCTION", status="CONSTRUCTION", visit=VISIT),
        "open_as": _order(stage="PRODUCTION", visit=VISIT),
        "closed_main": _order(main=["가짜본기사"], visit=VISIT),
        "closed_main_dict": _order(main=[{"name": "가짜본기사"}], visit=VISIT),
        "closed_old": _order(visit=VISIT),
        "closed_empty": _order(main=[], visit=VISIT),
        "closed_blank": _order(main=["  "], visit=VISIT),
        "closed_str": _order(main="가짜본기사", visit=VISIT),
        "cs_main": _order(stage="CS", status="AS_COMPLETED", main=["가짜본기사"]),
    }
    stmt = (select(OrderScheduleDate.order_id, OrderScheduleDate.kind,
                   rk.kind_pair_case(OrderScheduleDate.kind, Order).label("ok"))
            .join(Order, Order.id == OrderScheduleDate.order_id)
            .where(OrderScheduleDate.order_id.in_(list(cases.values()))))
    seen = {(oid, kind): bool(ok) for oid, kind, ok in db_session.execute(stmt)}
    expected_construction = {"plain", "open_as", "closed_main", "closed_main_dict", "cs_main"}
    for name, oid in cases.items():
        order = _loaded(oid)
        py_cons = not rk.row_kind(order, on_construction_date=True, on_as_visit_date=False).is_as
        assert seen[(oid, "construction")] is py_cons, name
        assert py_cons is (name in expected_construction), name
        if (oid, "as_visit") in seen:
            py_visit = rk.row_kind(order, on_construction_date=False, on_as_visit_date=True).is_as
            assert seen[(oid, "as_visit")] is py_visit, name
        assert rk.has_main_installers(order) is mi.has_main(order.structured_data), name


def test_main_installers_clause_compiles_for_both_databases() -> None:
    clause = rk.main_installers_clause(Order)
    assert "#>>" in str(clause.compile(dialect=postgresql.dialect()))
    assert "JSON_EXTRACT" in str(clause.compile(dialect=sqlite.dialect()))


def _as_again(*, visit: str | None = VISIT, received: str = "2026-12-16") -> int:
    """설치를 못 하고 AS 로 다시 나가는 주문(운영 #6033) — 시공일 12-14 · 12-20, AS 접수 12-16."""
    oid = _order(main=["가짜본기사"], cons=f"{CONS},{VISIT}", visit=visit)
    order = _loaded(oid)
    sd = copy.deepcopy(order.structured_data)
    sd["shipment"]["construction_workers"] = ["가짜본기사"]
    sd["as_lifecycle"] = {"current_cycle_id": "a1", "cycles": [
        {"cycle_id": "a1", "received_date": received, "transitions": [{"to": "RECEIVED"}]}]}
    order.structured_data = sd
    flag_modified(order, "structured_data")
    db_session.commit()
    return oid


def test_as_again_day_is_as_row_and_keeps_units(app) -> None:
    """사장님 2026-12-23 "AS로 세고 자수는 빼기" — 다시 가는 날은 AS 1 · 시공 0, 남은 자수에서는 그대로 뺀다."""
    for visit in (VISIT, None):  # 방문일 없이 시공일로만 잡은 날도 같다
        oid = _as_again(visit=visit)
        assert _kind_on(oid, CONS) == (False, False) and _kind_on(oid, VISIT) == (True, False)
        agg = _agg(oid)
        assert agg["construction_counts"] == {CONS: 1} and agg["as_visit_counts"] == {VISIT: 1}
        control = _agg(_as_again(visit=visit, received="2026-12-22"))  # 대조군: 접수가 더 뒤 = 원래 시공한 날
        assert control["construction_counts"] == {CONS: 1, VISIT: 1} and control["as_visit_counts"] == {}
        same = {k: v for k, v in agg.items() if k not in ("construction_counts", "as_visit_counts")}
        assert same == {k: v for k, v in control.items() if k in same}  # 인원 · 자수 집계는 그대로


def test_as_again_day_sheet_keeps_person_units(app) -> None:
    """하루치 출고표: AS 줄이지만 줄 자수와 기사별 자수를 센다. 평범한 AS 방문 줄은 0(대조군)."""
    def entry(oid: int) -> dict:
        row = _loaded(oid)
        attach_shipment_row_kinds([row], target_date=VISIT)
        return _prepare_entry(row, False)[0]

    again, plain = entry(_as_again()), entry(_order(main=["가짜본기사"], visit=VISIT))
    assert again["is_as"] and again["units"] > 0 and sum(again["shares"].values()) == again["units"]
    assert plain["is_as"] and plain["units"] == 0
