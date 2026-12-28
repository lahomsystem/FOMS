"""설치 시공비 — AS 난 주문: 본 시공 줄은 본 시공자, AS 줄은 AS 담당(설계서 2026-12-15-as-main-installer-and-as-pay §2.4~2.6).

사장님 12-15 "주문 1건에 대해 as 발생 될 경우 본 시공자, as 나간 시공자" · "김대수 에게 시공비를 주는 건 회계 담당자가
내역을 보고 판단 해" · "시공자 잘 못 이면 as 시공비 없이 무상 처리 함" · "대신 나간 사람은 받음".

단가 · 이름은 꾸민 것이다(저장소 공개). 월급 AS 기사님은 시험 명단의 '최에이'.
"""
from __future__ import annotations

from dataclasses import replace
from types import SimpleNamespace

from foms.services.installer_pay.as_cases import as_case_dict, as_cases_from_structured, case_for
from foms.services.installer_pay.issues import ISSUE_KINDS
from foms.services.installer_pay.lines import REASON_AS_CHECK, REASON_WORKERS_CHANGED, AsConfirm, build_lines
from foms.services.installer_pay.line_types import REASON_AS_PAY_DECIDE, AsCase
from foms.services.installer_pay.order_input import order_from_structured
from tests.domains._installer_pay_support import AS_DAY, CONFIG, D, M, ROSTER, _as_order, _load_app_or_skip, it, od


def _build(orders, confirms=()):
    return build_lines(M, list(orders), roster=ROSTER, config=CONFIG, as_confirms=list(confirms))


def _case(**kw):
    base = dict(cycle_id="c1", visit_date=AS_DAY, billing="free", current=True)
    base.update(kw)
    return AsCase(**base)


def _as_lines(out):
    return {ln.worker: ln for ln in out.as_lines}


# ── AS 줄 판정 ─────────────────────────────────────────
def test_main_installer_on_as_visit_keeps_both_lines():
    """본 시공자가 AS 도 나가면 본 시공 줄과 AS 줄이 둘 다 선다."""
    order = od(9, it("a", 4, ("김일",)), status="AS_RECEIVED", as_visit_date=AS_DAY, as_workers=("김일",),
               main_workers=("김일",), as_cases=(_case(),))
    out = _build([order])
    assert [(ln.worker, ln.day) for ln in out.product_lines] == [("김일", D)]
    assert [(ln.worker, ln.day, ln.case.cycle_id) for ln in out.as_lines] == [("김일", AS_DAY, "c1")]


def test_salaried_free_as_is_zero_and_closed():
    out = _build([_as_order(as_workers=("최에이",), as_cases=(_case(billing="free"),))])
    line = _as_lines(out)["최에이"]
    assert (line.amount, line.confirmed, line.salaried, line.checks) == (0, True, True, ())


def test_salaried_paid_as_needs_decision():
    out = _build([_as_order(as_workers=("최에이",), as_cases=(_case(billing="paid", customer_amount=150_000),))])
    line = _as_lines(out)["최에이"]
    assert (line.amount, line.confirmed, line.salaried, line.checks) == (0, False, True, (REASON_AS_PAY_DECIDE,))
    assert line.case.customer_amount == 150_000
    assert "AS_PAY_DECIDE" in {k.code for k in ISSUE_KINDS}


def test_confirmed_amount_wins_over_decision():
    case = _case(billing="paid", customer_amount=150_000)
    for amount in (30_000, 0):   # [시공비 드림] · [0원으로 닫기]
        out = _build([_as_order(as_workers=("최에이",), as_cases=(case,))],
                     confirms=[AsConfirm(AS_DAY, 9, "최에이", "최에이", amount=amount)])
        [line] = out.as_lines
        assert (line.amount, line.confirmed, line.checks) == (amount, True, ())
        assert line.case is case   # 확정 줄에도 건 정보가 실린다


def test_fault_by_main_installer_is_zero_with_chip():
    order = _as_order(as_workers=("김일", "이이"), main_workers=("김일",), as_cases=(_case(fault=True),))
    got = {w: (ln.amount, ln.confirmed, ln.fault_own, ln.checks) for w, ln in _as_lines(_build([order])).items()}
    # 본인은 0원으로 닫히고, 같이 나간 다른 사람은 지금 규칙(담당자가 금액을 정한다).
    assert got == {"김일": (0, True, True, ()), "이이": (0, False, False, (REASON_AS_CHECK,))}
    assert as_case_dict(_as_lines(_build([order]))["김일"])["fault_own"] is True


def test_fault_by_main_installer_zeroes_confirmed_amount_too():
    """기사님 AS 금액을 이미 넣은 줄도 시공 잘못이면 0원 · '시공 잘못 · 0원'(스테이징 확인 12-15)."""
    order = _as_order(as_workers=("김일",), main_workers=("김일",), as_cases=(_case(fault=True),))
    [line] = _build([order], confirms=[AsConfirm(AS_DAY, 9, "김일", "김일", amount=30_000)]).as_lines
    assert (line.amount, line.confirmed, line.fault_own, line.checks) == (0, True, True, ())
    off = _as_order(as_workers=("김일",), main_workers=("김일",), as_cases=(_case(fault=False),))
    [line] = _build([off], confirms=[AsConfirm(AS_DAY, 9, "김일", "김일", amount=30_000)]).as_lines
    assert (line.amount, line.fault_own) == (30_000, False)


def test_fault_covered_by_someone_else_follows_current_rule():
    order = _as_order(as_workers=("이이",), main_workers=("김일",), as_cases=(_case(fault=True),))
    [line] = _build([order]).as_lines
    assert (line.worker, line.confirmed, line.fault_own, line.checks) == ("이이", False, False, (REASON_AS_CHECK,))
    # 월급 기사님이 대신 나가도 지금 규칙(0원으로 닫힘).
    [tech] = _build([_as_order(as_workers=("최에이",), main_workers=("김일",), as_cases=(_case(fault=True),))]).as_lines
    assert (tech.confirmed, tech.salaried, tech.fault_own) == (True, True, False)


def test_case_follows_visit_date_then_current():
    old = _case(cycle_id="c1", visit_date="2026-12-02", current=False, fault=True)
    now = _case(cycle_id="c2", visit_date=None)
    order = od(9, status="AS", as_cases=(old, now))
    assert case_for(order, "2026-12-02") is old
    assert case_for(order, AS_DAY) is now
    assert case_for(od(9, status="AS"), AS_DAY) is None


def test_old_order_without_cases_is_unchanged():
    out = _build([_as_order(as_workers=("최에이", "김일"))])
    got = {w: (ln.amount, ln.confirmed, ln.checks, ln.salaried, ln.case) for w, ln in _as_lines(out).items()}
    assert got == {"최에이": (0, True, (), True, None), "김일": (0, False, (REASON_AS_CHECK,), False, None)}


# ── structured_data 읽기 ───────────────────────────────
def _sd(main=None, *, cycles=None, current="c2", billing=None, now=("이이",)):
    shipment = {"construction_workers": list(now)}
    if main is not None:
        shipment["main_installers"] = list(main)
    if billing is not None:
        shipment["as_billing"] = billing
    sd = {"schedule": {"construction": {"date": D}}, "items": [{"product_name": "붙박이장"}], "shipment": shipment}
    if cycles is not None:
        sd["as_lifecycle"] = {"current_cycle_id": current, "cycles": cycles}
    return sd


def _from(sd, status="AS_RECEIVED"):
    names = (sd.get("shipment") or {}).get("construction_workers") or []
    return order_from_structured(9, sd, status=status, units_of=lambda item: 5, workers_of=lambda item: (names, True))


def _cycle(cid, visit=None, **kw):
    tr = [{"command": "AS_SCHEDULE", "payload": {"visit_date": visit}}] if visit else []
    return {"cycle_id": cid, "transitions": tr, "pre_register": {"construction_workers": {"before": ["김일"]}}, **kw}


def test_has_main_order_is_not_flagged_as_workers_changed():
    cycles = [_cycle("c1", "2026-12-02", installer_fault={"value": True},
                     billing_snapshot={"type": "paid", "amount": 80_000}),
              _cycle("c2", AS_DAY)]
    got = _from(_sd(["김일"], cycles=cycles, billing={"type": "free"}))
    assert (got.workers_changed, got.main_workers) == (False, ("김일",))
    old, now = got.as_cases
    assert (old.cycle_id, old.visit_date, old.fault, old.billing, old.customer_amount, old.current) == \
        ("c1", "2026-12-02", True, "paid", 80_000, False)
    assert (now.cycle_id, now.visit_date, now.fault, now.billing, now.current) == ("c2", AS_DAY, False, "free", True)


def test_old_order_still_flags_workers_changed():
    got = _from(_sd(None, cycles=[_cycle("c2")]))
    assert (got.workers_changed, got.main_workers) == (True, ())


def test_legacy_as_order_without_cycles_has_one_case():
    got = _from(_sd(None, billing={"type": "paid", "amount": 50_000}))
    assert [(c.cycle_id, c.billing, c.customer_amount, c.current) for c in got.as_cases] == [(None, "paid", 50_000, True)]
    assert as_cases_from_structured(_sd(None), "CONSTRUCTION_DONE") == ()


def test_sales_delivery_order_has_no_as_line_but_keeps_main_line():
    """영업 전달 AS 는 시공비에 올리지 않는다 — 본 시공 줄만 남는다(사장님 12-16 "영업 전달 건이라 시공비에 리스트업 되면 안 돼")."""
    sd = _sd(["김일"], now=("김일",))
    sd["schedule"]["as_visit"] = {"date": AS_DAY}
    assert _from(sd).as_visit_date == AS_DAY
    sd["shipment"]["sales_delivery"] = True
    got = _from(sd)
    assert got.as_visit_date is None
    out = _build([replace(got, as_workers=("김일",))])
    assert not out.as_lines
    assert [ln.worker for ln in out.product_lines] == ["김일"]


def test_month_view_main_line_uses_main_installer():
    """정산 화면 읽기: 본 시공 줄 이름은 본 시공자 칸, AS 줄 이름은 지금 칸(AS 담당)."""
    _load_app_or_skip()
    from foms.services.installer_pay.month_view import _order_in

    sd = _sd(["김일"], cycles=[_cycle("c2", AS_DAY)], billing={"type": "free"}, now=("최에이",))
    sd["schedule"]["as_visit"] = {"date": AS_DAY}
    row = SimpleNamespace(id=9, structured_data=sd, status="AS_RECEIVED", is_regional=False,
                          shipping_scheduled_date=None, scheduled_date=None)
    order = _order_in(row, {})
    assert order.items[0].workers == ("김일",) and order.as_workers == ("최에이",)
    out = _build([replace(order, items=tuple(replace(i, units=4) for i in order.items))])   # 자수는 규격 칸 몫
    assert [ln.worker for ln in out.product_lines] == ["김일"]
    assert REASON_WORKERS_CHANGED not in {c.reason for c in out.checks}
    assert [(ln.worker, ln.salaried) for ln in out.as_lines] == [("최에이", True)]


def test_fault_own_without_main_cell_uses_current_workers():
    """본 시공자 칸이 없어도 AS 접수가 시공자 칸을 안 비웠으면 지금 칸이 본 시공자다 — 그 사람이 나간 시공 잘못 AS 는 0원."""
    sd = _sd(None, cycles=[_cycle("c2", AS_DAY, installer_fault={"value": True})], now=("김일",))
    sd["schedule"]["as_visit"] = {"date": AS_DAY}
    got = _from(sd)
    assert (got.workers_changed, got.main_workers) == (False, ("김일",))
    [line] = _build([replace(got, as_workers=("김일",))]).as_lines
    assert (line.worker, line.amount, line.confirmed, line.fault_own) == ("김일", 0, True, True)


def test_month_view_reinstall_after_reception_uses_current_workers():
    """본 시공자 칸은 그 칸을 적은 AS 접수 날까지만 — 그 뒤 새 시공일(다시 시공) 품목은 지금 시공자 칸이다."""
    _load_app_or_skip()
    from foms.services.installer_pay.month_view import _order_in

    sd = _sd(["김일"], cycles=[_cycle("c2")], now=("이이",))
    sd["shipment"]["main_installers_until"] = "2026-12-05"
    sd["items"] = [{"product_name": "붙박이장"}, {"product_name": "붙박이장", "construction_date": "2026-12-20"}]
    row = SimpleNamespace(id=9, structured_data=sd, status="CONSTRUCTION", is_regional=False,
                          shipping_scheduled_date=None, scheduled_date=None)
    order = _order_in(row, {})
    assert [(i.dates, i.workers) for i in order.items] == [((D,), ("김일",)), (("2026-12-20",), ("이이",))]


# ── 확정한 뒤 시공자 칸이 바뀐 AS ─────────────────────────────
def test_confirm_on_empty_slot_follows_worker_written_later():
    """시공자 칸이 빈 채로 확정하고 나중에 그 기사님을 넣어도 AS 한 건은 한 줄이다."""
    for slot in ("", "이이"):   # 빈 칸 · 다른 이름이 적혀 있던 칸
        out = _build([_as_order(as_workers=("김일",), as_cases=(_case(),))],
                     confirms=[AsConfirm(AS_DAY, 9, slot, "김일", amount=50_000, entry_id=51)])
        [line] = out.as_lines
        assert (line.worker, line.slot_worker, line.amount, line.confirmed, line.checks, line.entry_id) == (
            "김일", "김일", 50_000, True, (), 51)


def test_confirm_for_someone_else_keeps_both_lines():
    """확정한 기사님과 나중에 적은 기사님이 다르면 누구 몫인지 모르므로 둘 다 보인다."""
    out = _build([_as_order(as_workers=("김일",), as_cases=(_case(),))],
                 confirms=[AsConfirm(AS_DAY, 9, "", "박삼", amount=50_000)])
    lines = _as_lines(out)
    assert (lines["박삼"].amount, lines["박삼"].confirmed) == (50_000, True)
    assert (lines["김일"].confirmed, lines["김일"].checks) == (False, (REASON_AS_CHECK,))


def test_confirm_stays_when_its_slot_is_still_there():
    """확정한 칸이 그대로 있으면 옮기지 않는다 — 대신 간 기사님의 줄도 따로 선다."""
    out = _build([_as_order(as_workers=("김일", "박삼"), as_cases=(_case(),))],
                 confirms=[AsConfirm(AS_DAY, 9, "김일", "박삼", amount=50_000)])
    assert sorted((ln.slot_worker, ln.confirmed) for ln in out.as_lines) == [("김일", True), ("박삼", False)]
