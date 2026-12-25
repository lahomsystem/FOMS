"""영업 수수료의 셈 · 마감이 옛 코드와 새 코드에서 같은지 본다."""
from __future__ import annotations

import copy
import importlib
import itertools
from datetime import date, datetime

import pytest

from db import db_session
from models import (
    SalesCommissionInput,
)
from tests.domains._crew_pay_money_support import answer, step
from tests.domains._commission_money_support import still  # noqa: F401 — 시험이 이름으로 받는 준비물
from tests.domains._commission_money_support import (
    FL,
    MONTH,
    OTHER,
    RATES,
    SHAPES,
    by_name,
    change,
    close,
    cut,
    freelancer,
    new,
    old,
    plant,
    sale,
    twice,
)



def recost(order_id, **fields) -> None:
    row = db_session.get(SalesCommissionInput, order_id)
    for key, value in fields.items():
        setattr(row, key, value)
    db_session.commit()


# --------------------------------------------------------------------------
# 1. 셈(순수 함수)
# --------------------------------------------------------------------------
AMOUNTS = (None, -1, 0, 1, 49, 12, 1_234, 1_250, 99_999, 1_234_567, 98_765_432)
BPS = (None, 0, 1, 330, 413, 625, 10_000)


def both(name, *args, **kw):
    new_name = {"_as_int": "as_int"}.get(name, name)
    want, got = answer(getattr(old("calc"), name), *args, **kw), answer(getattr(new("calc"), new_name), *args, **kw)
    assert got == want, (name, args, kw)
    return want


def test_commission_amount_rounds_the_same():
    said = {(base, bp): both("commission_amount", base, bp) for base in AMOUNTS[1:] for bp in BPS[1:]}
    assert said[(-1, 413)] == 0 and said[(12, 413)] == 0 and said[(1_250, 10_000)] == 1_250
    assert said[(1_234, 413)] == 51  # 50.96 은 올림
    assert said[(12, 625)] == 1      # 0.75 는 올림
    assert said[(49, 1)] == 0


def test_line_commission_same():
    for price, cost, off, bp in itertools.product(AMOUNTS, (None, 0, 500, 1_000_000), (None, 0, 100, 100_001), BPS):
        both("line_commission", price, cost, off, bp)
    assert both("line_commission", 2_500_123, 1_000_000, 100_001, 413) == 57_825
    assert both("line_commission", 1, None, 0, 413) is None


def test_tax_same():
    for gross in AMOUNTS[1:]:
        for tax in ("WITHHOLD_3_3", "VAT_10", "NONE", "모름", ""):
            both("tax_breakdown", gross, tax)
    assert both("tax_breakdown", 1_234_567, "WITHHOLD_3_3") == {
        "gross": 1_234_567, "tax_income": 37_030, "tax_local": 3_700, "vat": 0, "net": 1_193_837}
    assert both("tax_breakdown", 1_234_567, "VAT_10")["net"] == 1_358_023
    assert both("tax_breakdown", 1, "모름")["오류"] == "ValueError"


def test_rate_choice_same():
    later = {"effective_month": "2030-03", "lahom_bp": 500, "haud_bp": None, "personal_bp": "900"}
    again = {**later, "lahom_bp": 510}
    tables = (None, (), [RATES], [later, RATES], [RATES, later, again], ["글", {}, {"effective_month": "x"}, RATES])
    for rates, month, deal, over in itertools.product(
            tables, ("2029-12", "2030-01", "2030-03", " 2030-03 ", "2030-3", None, 7), ("LAHOM", "HAUD", "PERSONAL", "MANUAL", "모름"),
            (None, 0, 555, "44", True, "글")):
        both("rate_bp_for", rates, month, deal, over)
    calc = old("calc")
    assert both("rate_bp_for", [RATES, later, again], "2030-03", calc.DEAL_LAHOM, None) == 510
    assert both("rate_bp_for", [RATES, later], "2030-02", calc.DEAL_LAHOM, None) == 413
    assert both("rate_bp_for", [RATES], "2030-02", calc.DEAL_LAHOM, 0) == 0
    assert both("rate_bp_for", [RATES], "2030-02", calc.DEAL_MANUAL, None) is None


def test_owner_and_dates_same():
    names = (None, "", FL, f" {FL} ", OTHER, "라홈", "네이버 라홈점", "하우드", "숨고", "아무개", 3)
    tables = ({FL: 7, OTHER: 8}, {f" {FL} ": "7", "": 1, OTHER: True}, {FL: "글"}, None)
    for orderer, manager, naver, table in itertools.product(names, names, (True, False), tables):
        both("resolve_owner", orderer, manager, is_naver=naver, match_map=table)
    assert both("resolve_owner", "라홈", FL, is_naver=False, match_map=tables[0])[0] == 7
    days = (None, "", "2030-03-01", "2030.3.1", "2030/03/01 10:00", "2030-03-01,2030-03-02", "2030-02-31", "글", 3,
            date(2030, 2, 1), datetime(2030, 1, 1, 9))
    for one, two, three in itertools.product(days, days, (None, datetime(2030, 3, 4))):
        both("eligibility_date", one, two, three)
        both("measurement_month", one, two, three)
        for start in ("2030-03", " 2030-02 ", "2030-3", None):
            both("is_eligible", one, two, three, start)
    for stage, day in itertools.product((None, "", "CS", " cs ", "COMPLETED", "PRODUCTION"), days):
        both("completion_month", stage, day)


def test_order_reading_same():
    for shape in SHAPES:
        both("commission_shipping_price", copy.deepcopy(shape))
        both("extract_order_fields", copy.deepcopy(shape))
        for who in (7, "7", True, None, "글"):
            both("sales_deduction_total", copy.deepcopy(shape), who)
    assert both("commission_shipping_price", SHAPES[7]) == 4_000_000
    assert both("commission_shipping_price", SHAPES[8]) == 0
    assert both("sales_deduction_total", SHAPES[13], 7) == 100_056
    assert both("_as_int", "3") == 3


# --------------------------------------------------------------------------
# 2. 한 달 줄
# --------------------------------------------------------------------------
MONTHS = ("2030-01", "2030-02", "2030-03", "2030-04", "2030-12")


def test_month_rows_same(app, still, monkeypatch):
    """달 · 기준 · 사람마다 줄 전부와 합계, 비슷한 이름 알림, 주문 하나만 다시 읽은 줄."""
    def story(home):
        seeded = plant()
        model = home("read_model")
        out: dict = {f"{who}/{month}/{basis}": answer(model.commission_rows, db_session, seeded[who], month, basis)
                     for who in ("fl", "other") for month in MONTHS for basis in ("completion", "measurement")}
        out["거절"] = [answer(model.commission_rows, db_session, *args) for args in (
            (seeded["fl"], "2030-13"), (seeded["fl"], None), (seeded["fl"], MONTH, "x"), (seeded["boss"], MONTH), (999, MONTH))]
        out["하나씩"] = {key: answer(model.commission_row_for_order, db_session, oid) for key, oid in seeded["ids"].items()}
        out["없는 주문"] = answer(model.commission_row_for_order, db_session, 9_999)
        out["지금 값"] = answer(model.current_values, db_session, [*seeded["ids"].values(), 9_999], seeded["fl"])
        out["빈 물음"] = answer(model.current_values, db_session, [], seeded["fl"])
        return out

    said = twice(monkeypatch, story)["답"]
    done = said["fl/2030-03/completion"]
    rows = by_name(done)
    assert rows["라홈고객"]["commission"] == 57_824 and rows["라홈고객"]["deduction_total"] == 100_034
    assert [edit["field"] for edit in rows["라홈고객"]["self_edits"]] == ["parties.orderer.name", "parties.manager.name"]
    assert (rows["개인고객"]["deal_type"], rows["개인고객"]["commission"]) == ("PERSONAL", 121_113)
    assert (rows["숨고고객"]["state"], rows["하우드고객"]["state"]) == ("WAIT_RATE", "WAIT_COST")
    assert (rows["지정고객"]["rate_bp"], rows["덮은고객"]["commission"], rows["손해고객"]["commission"]) == (555, 0, 0)
    assert (rows["네이버고객"]["deal_type"], rows["다른채널"]["deal_type"]) == ("LAHOM", "MANUAL")
    assert {"칸고객", "-", "실측없는고객", "빈글고객"} <= set(rows)
    gone = {"시작전고객", "옛접수고객", "다음달고객", "예상고객", "엉킨고객", "어긋난고객", "남의고객", "직원고객", "협력고객", "초안고객",
            "지운고객", "옛주문고객"}
    assert not gone & set(rows)
    assert [near["name_seen"] for near in done["near_misses"]] == [f"{FL}2", "가짜 프리", "프리"]
    assert done["summary"]["total_commission"] == sum(row["commission"] or 0 for row in done["rows"] if row["state"] == "DONE") > 0
    guess = said["fl/2030-03/measurement"]
    assert by_name(guess)["예상고객"]["state"] == "FORECAST" and by_name(guess)["예상고객"]["commission"] == 112_508
    assert guess["rows"][-1]["customer_name"] == "미정고객"  # 시공일이 빈 줄은 맨 뒤
    assert {"실측없는고객", "빈글고객"} <= set(by_name(guess))
    assert [one["글"] for one in said["거절"]] == ["month", "month", "basis", "freelancer", "freelancer"]
    assert said["하나씩"]["라홈"]["commission"] == 57_824 and said["하나씩"]["하우드 전"]["state"] == "FORECAST"
    assert {key for key, row in said["하나씩"].items() if row is None} >= {"시작 전", "직원", "협력사", "초안", "지움"}


def test_no_freelancer_and_many_near_names_same(app, still, monkeypatch):
    """켜진 프리랜서가 없을 때, 꺼 둔 사람, 비슷한 이름이 스물을 넘을 때."""
    def story(home):
        first = sale()
        model = home("read_model")
        out = [answer(model.commission_row_for_order, db_session, first)]
        off, fl = freelancer("꺼둔가짜", active=False), freelancer(rates=())
        sale("요율 없는 줄", cost=5)
        for number in range(23):
            sale(f"비슷 {number}", manager=f"{FL} {number}")
        out += [answer(model.commission_rows, db_session, who, MONTH) for who in (off, fl)]
        return out

    said = twice(monkeypatch, story)["답"]
    assert said[0] is None and said[1]["글"] == "freelancer"
    assert len(said[2]["near_misses"]) == 20 and by_name(said[2])["요율 없는 줄"]["state"] == "WAIT_RATE"


@pytest.mark.parametrize("tax", ("NONE", "WITHHOLD_3_3", "VAT_10"))
def test_closing_freezes_same_money(app, still, monkeypatch, tax):
    """마감 사본에 굳는 줄 · 합계 · 세금 · 내려받는 파일. 뒤에 바뀐 주문은 다음 달 조정 줄로 넘어간다."""
    def story(home):
        seeded = plant(tax)
        ids, fl, shut = seeded["ids"], seeded["fl"], home("closing")
        out: dict = {"1월": close(home, fl, "2030-01"), "미리": answer(shut.preview_closing, db_session, fl, "2030-02"),
                     "2월": close(home, fl, "2030-02")}
        out["2월 뒤 줄"] = answer(home("read_model").commission_rows, db_session, fl, "2030-02")
        change(ids["라홈"], lambda sd: sd["settlement"]["deductions"].append(cut(fl, -200_000, "늦음")))
        recost(ids["네이버"], install_cost=300_000)
        out["조정"] = answer(home("adjust").compute_adjustments, db_session, fl)
        out["조정 없음"] = answer(home("adjust").compute_adjustments, db_session, seeded["other"])
        out["3월 미리"] = answer(shut.preview_closing, db_session, fl, MONTH)
        out["3월"] = close(home, fl, MONTH)
        change(ids["라홈"], lambda sd: sd["settlement"]["deductions"][-1].update(voided_at="2030-04-01T09:00:00"))
        recost(ids["숨고 요율"], rate_override_bp=600)
        recost(ids["개인"], install_cost=None)
        recost(ids["고친 요율"], rate_override_bp=None)
        change(ids["손해"], deleted_at="2030-04-01")
        change(ids["품목 여럿"], erp_stage_code="PRODUCTION")
        change(ids["네이버"], lambda sd: sd.update(items=[]))
        out["4월 조정"] = answer(home("adjust").compute_adjustments, db_session, fl)
        out["4월"] = close(home, fl, "2030-04")
        out["지급"] = step(lambda: shut.closing_payload(shut.mark_paid(db_session, 1, actor_user_id=1), with_lines=False))
        out["목록"] = answer(shut.list_closings, db_session, fl)
        rows_home = home("read_model") if home is old else importlib.import_module("foms.areas.commission.queries.rows")
        out["든 주문"] = [answer(rows_home.closed_order_ids, db_session, who) for who in (None, fl, seeded["other"])]
        out["한 달"] = [answer(shut.closing_for_month, db_session, fl, month) for month in ("2030-02", "2030-09")]
        out["파일"] = [answer(home("export").build_closing_csv, one) for one in shut.list_closings(db_session, fl)]
        return out

    said = twice(monkeypatch, story)["답"]
    assert said["1월"]["gross"] > 0 and said["미리"]["totals"]["gross"] == said["2월"]["gross"] > 0
    assert not {"라홈고객", "네이버고객"} & set(by_name(said["2월 뒤 줄"]))
    late = {line["label"].split(" · ")[0]: line["commission"] for line in said["조정"][0]}
    assert late == {"라홈고객": -8_260, "네이버고객": 8_260}
    assert {line["kind"] for line in said["3월"]["lines"]} == {"NORMAL", "ADJUST"}
    assert said["3월"]["gross"] == sum(line["commission"] for line in said["3월"]["lines"])
    net = {"NONE": lambda s: s["gross"], "VAT_10": lambda s: s["gross"] + s["vat"],
           "WITHHOLD_3_3": lambda s: s["gross"] - s["tax_income"] - s["tax_local"]}[tax]
    assert said["3월"]["net"] == net(said["3월"]) and (tax == "NONE" or said["3월"]["net"] != said["3월"]["gross"])
    assert {skip["reason"] for skip in said["4월 조정"][1]} >= {"GONE", "STAGE", "WAIT_COST"}
    assert said["지급"]["status"] == "PAID" and said["한 달"][1] is None
    assert any("조정" in text for text in said["파일"]) and "지급일" in said["파일"][-1]


def test_adjust_pure_lines_same():
    base = {"order_id": 3, "kind": "NORMAL", "deal_type": "LAHOM", "rate_bp": 413, "commission": 100, "completion_month": "2030-02",
            "label": "굳힌 글"}
    now = {"stage_done": True, "shipping_price": 1_000_000, "install_cost": 100, "rate_override_bp": None, "deduction_total": 0,
           "customer_name": "가짜", "product_summary": ""}
    lists = [[{**base, "kind": "ADJUST", "commission": "7"}, "글", {"order_id": "x"}, base], None, "글", [{**base, "commission": None}]]
    for home_pair in [(old("adjust"), new("adjust"))]:
        want, got = ([answer(home.frozen_by_order, copy.deepcopy(lists)), *(
            answer(home.adjust_line, 3, base, paid, None if swap is None else {**now, **swap})
            for paid in (0, 41_296, 50_000)
            for swap in (None, {}, {"stage_done": False}, {"install_cost": None}, {"shipping_price": None}, {"rate_override_bp": 0},
                         {"rate_override_bp": 625}, {"deduction_total": 777}, {"deduction_total": None})),
            *(answer(home.line_label, row) for row in (now, {}, {"customer_name": None, "product_summary": "장"}))]
            for home in home_pair)
        assert got == want
    assert want[0]["3"] == {"base": base, "paid": 107}
    assert want[2][0]["commission"] == 41_296 and want[11] == [None, None]


def test_csv_odd_values_same():
    shots = [{}, {"lines": None}, {"lines": ["글", {}, {"label": "=1+1", "deal_type": "모름", "shipping_price": "글", "rate_bp": "x", "kind": "?"},
                                              {"label": "-빼기", "deal_type": "HAUD", "rate_bp": 425, "commission": -5, "kind": "ADJUST"},
                                              {"label": "-", "rate_bp": 450}, {"label": "@글", "rate_bp": 400}],
                              "tax_type": "VAT_10", "vat": 3, "gross": 30, "net": 33, "status": "이상", "closed_at": "2030-04-10 14:03"},
             {"tax_type": "WITHHOLD_3_3", "tax_income": 10, "tax_local": 1, "status": "PAID", "paid_at": "2030-04-11 09:00"}]
    want, got = ([answer(home("export").build_closing_csv, copy.deepcopy(shot)) for shot in shots] for home in (old, new))
    assert got == want and "'=1+1" in want[2] and "4.25" in want[2]
    assert old("export").export_filename(7, MONTH) == new("export").export_filename(7, MONTH)
