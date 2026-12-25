"""영업 수수료의 새 코드(``foms/areas/commission``)가 옛 코드와 같은 돈을 내는지 지킨다.

같은 준비물을 빈 DB 에 심고 옛것과 새것으로 한 번씩 돌려 답 · 저장된 줄 · 밖으로 나간 일을 견준다. 주소는 구역 스위치를
끄고 켜서 부른다. 빈 답끼리 같아지는 일을 막으려고, 있어야 할 숫자와 글도 함께 본다. 이름 · 금액 · 요율은 모두 꾸민 값이다.
"""
from __future__ import annotations

import copy
import importlib
import itertools
import json
import re
from datetime import date, datetime

import pytest
from sqlalchemy import event
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from db import db_session
from foms.services.sales_commission.settings import add_rate, load_settings, save_freelancer
from models import (
    ExternalOrderLink, Order, OrderFieldChange, OrderFreelancerLink, PartnerOrg, SalesCommissionClosing, SalesCommissionInput,
)
from tests.domains import test_crew_pay_money_same as crew
from tests.domains.test_crew_pay_money_same import answer, boom, broken_commit, freeze, partner_user, plain, step, stored, user, web

API = "/api/sales-commission"
FL, OTHER, MONTH = "가짜프리", "다른가짜", "2030-03"
TODAY, NOW = date(2030, 4, 5), datetime(2030, 4, 5, 1, 2, 3)
RATES = {"effective_month": "2030-01", "lahom_bp": 413, "haud_bp": 625, "personal_bp": 807}
TABLES = (SalesCommissionInput, SalesCommissionClosing, OrderFreelancerLink)
_SERVICE = "foms.areas.commission.service."


def old(name: str):
    return importlib.import_module(f"foms.services.sales_commission.{name}")


def new(name: str):
    return importlib.import_module(_SERVICE + name)


@pytest.fixture
def still(app, monkeypatch):
    """시계를 2030년 4월 5일로 멈추고, 밖으로 나가려던 푸시는 목록에 담는다."""
    sent: list = []
    for home in (old, new):
        for name in ("read_model", "closing", "adjust", "export", "statement_detail", "calc"):
            home(name)
        monkeypatch.setattr(home("deduction_notify"), "enqueue_push_for_notification",
                            lambda number, **kw: sent.append(["푸시", number]))
    importlib.import_module("foms.areas.commission.routes.api")
    importlib.import_module("foms.areas.commission.routes.page")
    freeze(monkeypatch, TODAY, NOW)

    def stamp(_mapper, _connection, row):
        row.closed_at = row.closed_at or NOW  # 표의 기본값은 진짜 시계를 본다
    event.listen(SalesCommissionClosing, "before_insert", stamp)
    yield sent
    event.remove(SalesCommissionClosing, "before_insert", stamp)


def twice(monkeypatch, story, sent=None) -> dict:
    """옛것 · 새것으로 한 번씩. 수수료 표에 저장된 줄도 답에 붙여 견준다."""
    def told(service):
        said = story(old if service is crew.old else new)
        return {"답": said, "표": stored(TABLES)}
    seen = crew.twice(monkeypatch, told, sent=sent, area="commission")
    return {"답": seen["답"]["답"], "표": seen["답"]["표"], "저장": seen["저장"], "밖으로": seen["밖으로"]}


# --------------------------------------------------------------------------
# 준비물
# --------------------------------------------------------------------------
def freelancer(name=FL, tax="NONE", start="2030-01", active=True, rates=(RATES,)) -> int:
    uid = user(name, "STAFF", "SALES")
    base = load_settings(db_session)[0]
    base = save_freelancer(db_session, uid, {"match_name": name, "start_month": start, "tax_type": tax, "active": active},
                           base_version=base, actor_user_id=None)[0]
    for rate in rates:
        base = add_rate(db_session, uid, rate, base_version=base, actor_user_id=None)[0]
    db_session.commit()
    return uid


def sale(customer="가짜고객", orderer="라홈 가짜점", manager=FL, *, stage="CS", built: str | None = "2030-02-10",
         measured: str | None = "2030-01-05", price=2_500_123, cost=None, bp=None, sd=None, **kw) -> int:
    body = {"parties": {"manager": {"name": manager}, "orderer": {"name": orderer}, "customer": {"name": customer}},
            "schedule": {"construction": {"date": built}, "measurement": {"date": measured}},
            "items": [{"product_name": "가짜장", "price": price}], "workflow": {"stage": stage}, **(sd or {})}
    row = Order(**{"received_date": "2030-01-02", "customer_name": customer, "phone": "010-0000-0000", "address": "가짜시",
                   "product": "가짜장", "status": "COMPLETED", "manager_name": manager, "is_erp_order": True,
                   "structured_data": body, "erp_stage_code": stage, "erp_construction_date": built,
                   "erp_measurement_date": measured, "created_at": datetime(2030, 1, 2), **kw})
    db_session.add(row)
    db_session.commit()
    if cost is not None or bp is not None:
        db_session.add(SalesCommissionInput(order_id=row.id, install_cost=cost, rate_override_bp=bp, version=1))
        db_session.commit()
    return int(row.id)


def cut(uid, amount=-100_001, did="d1", **kw) -> dict:
    return {"id": did, "department": "SALES", "charge_to_user_id": uid, "amount": amount, "reason": "가짜 재방문",
            "created_at": "2030-02-11T10:00:00", "created_by": "가짜회계", **kw}


def cuts(*entries) -> dict:
    return {"settlement": {"deductions": list(entries)}}


ITEMS = [{"product_name": "가짜 안방장", "spec": "2400x2300", "color": "화이트", "quantity": 1, "price": 3_200_000},
         {"product_name": "가짜 신발장", "price": 900_000},
         {"product_name": "가짜 선반", "spec": "900", "price": 350_000, "cancel": {"at": "2030-03-01", "by": "가짜"}}]
DRAWINGS = [{"key": "orders/drawings/a.png", "filename": "a.png"}, {"key": "orders/drawings/b.pdf", "filename": "b.pdf"}]


def plant(tax="NONE") -> dict:
    """줄을 고르고 버리는 갈래마다 주문 하나씩. 회계가 1번 계정이다."""
    boss = user("회계", "STAFF", "ACCOUNTING")
    fl, other = freelancer(tax=tax), freelancer(OTHER)
    org = PartnerOrg(name="꾸민 협력사")
    db_session.add(org)
    db_session.commit()
    ids = {
        "라홈": sale("라홈고객", cost=1_000_000, sd=cuts(
            cut(fl), cut(fl, -999, "d2", voided_at="2030-02-12"), cut(fl, -777, "d3", department="CS"),
            cut(other, -555, "d4"), cut(str(fl), "-33", "d5"), cut(fl, "글", "d6"))),
        "개인": sale("개인고객", FL, "아무개", stage="COMPLETED", built="2030-03-01", price=2_000_777, cost=500_000),
        "숨고": sale("숨고고객", "숨고", built="2030-03-05", cost=500_000),
        "숨고 요율": sale("지정고객", "숨고", built="2030-03-06", cost=500_000, bp=555),
        "고친 요율": sale("덮은고객", "라홈", built="2030-03-07", cost=100_000, bp=0),
        "네이버": sale("네이버고객", "가짜손님", built="2030-01-20", measured="2030-01-03", cost=500_000),
        "네이버 아님": sale("다른채널", "가짜손님", built="2030-01-21", cost=500_000),
        "하우드 전": sale("예상고객", "하우드", stage="PRODUCTION", built="2030-03-02", measured="2030-03-05", cost=700_000),
        "하우드": sale("하우드고객", "하우드 가짜점", built="2030-03-08", measured="2030-03-01"),
        "품목 여럿": sale("품목고객", built="2030-03-12,2030-03-13", cost=1_000_000, sd={
            "items": ITEMS, "totals": {"free_input_amount": 50_000}, "payment": {"free_input": "배송", "discount": 150_000},
            "drawing_current_files": DRAWINGS}),
        "손해": sale("손해고객", built="2030-03-14", price=100, cost=900_000),
        "시작 전": sale("시작전고객", measured="2029-12-28"),
        "실측 없음": sale("실측없는고객", measured=None, received_date="2030-03-03", cost=1),
        "실측 빈글": sale("빈글고객", measured="", received_date="", created_at=datetime(2030, 3, 4), cost=2),
        "실측 옛": sale("옛접수고객", measured=None, received_date="2029-11-01"),
        "다음 달": sale("다음달고객", built="2030-04-01", cost=10),
        "시공일 없음": sale("미정고객", stage="MEASURE", built=None, measured="2030-03-20"),
        "시공일 엉킴": sale("엉킨고객", built="2030-02-xx", sd={"schedule": {"construction": {"date": "2030-02-xx"},
                                                                  "measurement": {"date": "2030-01-05"}}}),
        "칸과 다름": sale("어긋난고객", built="2030-03-20", sd={"schedule": {"construction": {"date": "2030-05-20"},
                                                                 "measurement": {"date": "2030-01-05"}}}),
        "실측 글": sale("글실측고객", measured=None, received_date="2030-03-09", cost=6, sd={"schedule": {
            "construction": {"date": "2030-03-23"}, "measurement": {"date": "날 잡는 중"}}}),
        "남의 것": sale("남의고객", manager=OTHER, cost=1_000_000),
        "직원": sale("직원고객", manager="가짜직원"),
        "협력사": sale("협력고객", partner_org_id=org.id),
        "초안": sale("초안고객", status="DRAFT"),
        "지움": sale("지운고객", deleted_at="2030-02-20"),
        "옛 주문": sale("옛주문고객", is_erp_order=False),
        "비슷 담당": sale("비슷한고객", manager=f"{FL}2"),
        "비슷 발주": sale("띄운고객", "가짜 프리", manager="아무개"),
        "비슷 짧음": sale("짧은고객", manager="프리"),
        "비슷 한 글자": sale("한글자고객", manager="프"),
        "이름 빔": sale("", "라홈", sd={"parties": {"manager": {"name": FL}, "orderer": {"name": "라홈"}, "customer": "글"}},
                     customer_name="칸고객", cost=3),
        "이름 없음": sale("", "라홈", cost=4),
        "값 없음": sale("값없는고객", built="2030-03-21", cost=5, sd={"items": []}),
        "품목 글": sale("품목글고객", built="2030-03-22", cost=5, sd={"items": ["글", {"price": 7}]}),
    }
    for number, (key, channel) in enumerate((("네이버", "NAVER"), ("네이버", "CAFE"), ("네이버 아님", "CAFE"), ("네이버 아님", "NAVER"))):
        db_session.add(ExternalOrderLink(channel=channel, external_id=f"FAKE-{number}", order_id=ids[key]))
    for number, (key, path, who) in enumerate((("라홈", "parties.orderer.name", fl), ("라홈", "parties.customer.phone", fl),
                                               ("라홈", "parties.manager.name", fl), ("개인", "parties.orderer.name", boss))):
        db_session.add(OrderFieldChange(change_set_id=f"cs-{number}", order_id=ids[key], path=path, path_template=path,
                                        op="update", actor_user_id=who, created_at=datetime(2030, 2, 1, number)))
    for oid in ids.values():
        if not db_session.query(OrderFreelancerLink).filter_by(order_id=oid, user_id=fl).first():
            db_session.add(OrderFreelancerLink(order_id=oid, user_id=fl, relation="MANAGER"))
    db_session.commit()
    return {"boss": boss, "fl": fl, "other": other, "ids": ids}


def change(order_id, fn=None, **columns) -> None:
    order = db_session.get(Order, order_id)
    if fn:
        body = copy.deepcopy(order.structured_data)
        fn(body)
        order.structured_data = body
        flag_modified(order, "structured_data")
    for key, value in columns.items():
        setattr(order, key, value)
    db_session.commit()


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


SHAPES = (
    None, [], {}, {"items": "글"}, {"items": ITEMS}, {"items": ITEMS[:2]}, {"items": [ITEMS[2]]},
    {"items": ITEMS, "totals": {"items_total": 4_450_000, "free_input_amount": 50_000}, "payment": {"discount": 150_000}},
    {"items": ITEMS, "totals": {"items_total": 100}}, {"items": ITEMS, "payment": {"discount": 9_999_999}},
    {"totals": {"items_total": 700_000}}, {"items": [{"price": "1,234"}, "글", None, {"price": "글"}]},
    {"parties": "글", "schedule": {"measurement": "글"}}, cuts(cut(7), cut("7", "50"), cut(7, None), cut(8), cut(7, 5, department=" sales "),
                                                                    cut(7, -70_000, department="CS"), cut(7, -30_000, department=None)),
    {"settlement": "글"}, {"settlement": {"deductions": "글"}},
)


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


def by_name(said) -> dict:
    return {row["customer_name"]: row for row in said["rows"]}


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


# --------------------------------------------------------------------------
# 3. 마감 · 조정 · 내려받기
# --------------------------------------------------------------------------
def close(home, uid, month, actor=1):
    said = step(lambda: home("closing").closing_payload(home("closing").close_month(db_session, uid, month, actor_user_id=actor)))
    return said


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


def test_closing_refusals_same(app, still, monkeypatch):
    """마감 · 지급 · 취소가 막히는 까닭과 번호. 막힌 뒤에는 저장된 것이 없어야 한다."""
    def story(home):
        seeded = plant("WITHHOLD_3_3")
        fl, shut = seeded["fl"], home("closing")
        bare, off = freelancer("빈가짜"), freelancer("꺼둔가짜", active=False)
        out: dict = {"거절": [close(home, *args) for args in (
            (fl, "2030-3"), (fl, None), (True, MONTH), ("글", MONTH), (None, MONTH), (seeded["boss"], MONTH), (off, MONTH),
            (fl, "2030-05"), (bare, MONTH), (fl, "2029-12"))]}
        out["첫"] = close(home, fl, "2030-02")
        out["다시"] = [close(home, fl, month) for month in ("2030-02", "2030-01")]
        out["미리"] = [answer(shut.preview_closing, db_session, fl, month) for month in ("2030-02", "2030-01", MONTH, "2030-05", "x")]
        out["미리 빈"] = answer(shut.preview_closing, db_session, bare, MONTH)
        out["둘째"] = close(home, fl, MONTH)
        cancel = lambda number, reason: step(shut.cancel_closing, db_session, number, actor_user_id=1, reason=reason)  # noqa: E731
        paid = lambda number: step(lambda: shut.closing_payload(shut.mark_paid(db_session, number, actor_user_id=1)))  # noqa: E731
        out["취소"] = [cancel(1, "옛것"), cancel(2, ""), cancel(2, None), cancel(2, "가" * 501), cancel(99, "없음"), cancel(2, " 잘못 넣음 ")]
        out["지급"] = [paid(1), paid(1), paid(99)]
        out["지급 뒤"] = cancel(1, "늦음")
        out["이상한 물음"] = [paid("글"), answer(shut.closing_for_month, db_session, "글", MONTH), close(home, fl, MONTH, actor="글"), cancel(2, "비움")]
        first_flush = boom(IntegrityError("꾸민", {}, Exception("겹침")))
        event.listen(Session, "before_flush", first_flush)
        try:
            out["겹침"] = close(home, fl, MONTH)
        finally:
            event.remove(Session, "before_flush", first_flush)
        for row in db_session.query(crew.SystemSetting).all():
            row.setting_value = json.loads(json.dumps(row.setting_value).replace("WITHHOLD_3_3", "OTHER"))
        db_session.commit()
        out["세금 빔"] = [close(home, fl, MONTH), answer(shut.preview_closing, db_session, fl, MONTH)]
        return out

    seen = twice(monkeypatch, story)
    said = seen["답"]
    assert [one["번호"] for one in said["거절"]] == [400, 400, 400, 400, 400, 404, 404, 400, 400, 400]
    assert [one["번호"] for one in said["다시"]] == [409, 409]
    assert [one.get("번호") for one in said["취소"]] == [409, 400, 400, 400, 404, None]
    assert [one.get("번호") for one in said["지급"]] == [None, 409, 404] and said["지급 뒤"]["번호"] == 409
    assert said["이상한 물음"][0]["번호"] == 404 and said["이상한 물음"][1] is None
    assert said["겹침"]["번호"] == 409 and "그사이" in said["겹침"]["글"]
    assert said["세금 빔"][0]["번호"] == 400 and "세금 방식" in said["세금 빔"][0]["글"]
    assert [row["status"] for row in seen["표"]["sales_commission_closings"]] == ["PAID"]


# --------------------------------------------------------------------------
# 4. 회계 주소
# --------------------------------------------------------------------------
def reads(uid) -> tuple:
    return ("/freelancers", f"/rows?user_id={uid}", f"/rows?user_id={uid}&month=2030-03&basis=measurement", "/rows", "/rows?user_id=x",
            f"/rows?user_id={uid}&month=2030-13", f"/rows?user_id={uid}&basis=x", "/rows?user_id=1", f"/closings?user_id={uid}",
            "/closings", f"/closings/preview?user_id={uid}", f"/closings/preview?user_id={uid}&month=x", "/closings/preview",
            "/closings/preview?user_id=1", f"/export.csv?user_id={uid}&month=2030-02", f"/export.csv?user_id={uid}&month=2030-03",
            f"/export.csv?user_id={uid}", "/export.csv?month=2030-02")


def test_accounting_addresses_same(app, still, monkeypatch):
    def story(home):
        seeded = plant("WITHHOLD_3_3")
        ask, fl = web(app, seeded["boss"]), seeded["fl"]
        out: dict = {"마감 전": [ask(path, base=API) for path in reads(fl)]}
        out["마감"] = [ask("/closings", body, base=API) for body in (
            [1], {}, {"user_id": fl}, {"user_id": fl, "month": "2030-02"}, {"user_id": fl, "month": "2030-02"}, {"user_id": fl, "month": MONTH})]
        out["마감 뒤"] = [ask(path, base=API) for path in reads(fl)]
        out["취소"] = [ask("/closings/2", body, method="DELETE", base=API) for body in ([1], {}, {"reason": "잘못"}, {"reason": "또"})]
        out["지급"] = [ask(f"/closings/{number}/paid", {}, base=API) for number in (1, 1, 77)]
        with broken_commit(SQLAlchemyError("꾸민 고장")):
            out["고장"] = [ask("/closings", {"user_id": fl, "month": MONTH}, base=API),
                         ask(f"/export.csv?user_id={fl}&month=2030-02", base=API)]
        with broken_commit(IntegrityError("꾸민", {}, Exception("겹침"))):
            out["겹침"] = ask("/closings", {"user_id": fl, "month": MONTH}, base=API)
        return out

    seen = twice(monkeypatch, story)
    said = seen["답"]
    assert [code for code, _ in said["마감 전"]] == [200, 200, 200, 400, 400, 400, 400, 404, 200, 400, 200, 400, 400, 404, 404, 404, 400, 400]
    drawn = by_name(said["마감 전"][1][1]["data"])["품목고객"]["drawings"]
    assert [one["filename"] for one in drawn] == ["a.png", "b.pdf"]
    assert [code for code, _ in said["마감"]] == [400, 400, 400, 201, 409, 201]
    assert said["마감 뒤"][14][0] == 200 and "소득세" in said["마감 뒤"][14][1]
    assert [code for code, _ in said["취소"]] == [400, 400, 200, 404] and [code for code, _ in said["지급"]] == [200, 409, 404]
    assert [code for code, _ in said["고장"]] == [500, 500]
    logged = {row["action"] for row in seen["저장"]["security_logs"]}
    assert {"SALES_COMMISSION_CLOSED", "SALES_COMMISSION_PAID", "SALES_COMMISSION_CLOSING_CANCELLED", "SALES_COMMISSION_EXPORT_CSV"} <= logged


#: 저장 주소로 보내는 본문과 그때 나와야 할 번호. 앞에서 저장한 것이 뒤에 남는다.
SAVES = (
    ([1], 400), ("글", 400), ({"install_cost": "1000"}, 400), ({"install_cost": True}, 400), ({"install_cost": 1.5}, 400),
    ({"install_cost": -1}, 400), ({"install_cost": 10 ** 12 + 1}, 400), ({"rate_override_bp": 10_001}, 400),
    ({"rate_override_bp": -1}, 400), ({"rate_override_bp": "4"}, 400), ({"note": 3}, 400), ({"note": "가" * 501}, 400),
    ({"version": True}, 400), ({"version": "0"}, 400), ({"version": -1}, 400), ({"install_cost": 1, "version": 3}, 409),
    ({"install_cost": 1_200_000, "note": " 메모 "}, 200), ({"install_cost": 1}, 409), ({"rate_override_bp": 700, "version": 1}, 200),
    ({"note": None, "version": 2}, 200), ({"install_cost": None, "rate_override_bp": None, "version": 3}, 200), ({"version": 4}, 200),
    ({"install_cost": 0, "rate_override_bp": 10_000, "note": "가" * 500, "version": 5}, 200),
)


def test_cost_saving_same(app, still, monkeypatch):
    """시공비 · 지정 요율 · 메모를 넣는 주소의 답, 저장된 줄, 남긴 기록."""
    def story(home):
        ids = plant()
        ask, ids = web(app, ids["boss"]), ids["ids"]
        def put(key, body):
            return ask(f"/inputs/{ids.get(key, key)}", body, method="PUT", base=API)
        out: dict = {"차례": [put("하우드", body) for body, _code in SAVES]}
        out["대상"] = {str(key): put(key, {"install_cost": 5}) for key in ("초안", "지움", "협력사", "옛 주문", 9_999, "직원", "시작 전", "하우드 전")}
        with broken_commit(IntegrityError("꾸민", {}, Exception("겹침"))):
            out["겹침"] = put("시공일 엉킴", {"install_cost": 5})
        with broken_commit(SQLAlchemyError("꾸민 고장")):
            out["고장"] = put("시공일 엉킴", {"install_cost": 5})
        return out

    seen = twice(monkeypatch, story)
    said = seen["답"]
    assert [code for code, _ in said["차례"]] == [code for _body, code in SAVES]
    assert said["차례"][16][1]["data"]["input"] == {"order_id": 9, "install_cost": 1_200_000, "rate_override_bp": None, "note": "메모", "version": 1}
    assert said["차례"][18][1]["data"]["row"]["commission"] == 91_009
    assert said["차례"][17][1]["data"]["current"]["install_cost"] == 1_200_000
    assert [said["대상"][key][0] for key in ("초안", "지움", "협력사", "옛 주문", "9999", "직원", "시작 전")] == [404] * 5 + [200] * 2
    assert said["대상"]["직원"][1]["data"]["row"] is None
    assert (said["겹침"][0], said["고장"][0]) == (409, 500)
    kept = [row for row in seen["표"]["sales_commission_inputs"] if row["order_id"] == 9]
    assert (kept[0]["install_cost"], kept[0]["rate_override_bp"], kept[0]["version"], kept[0]["updated_by_user_id"]) == (0, 10_000, 6, 1)
    assert sum(row["action"] == "SALES_COMMISSION_INPUT_SAVED" for row in seen["저장"]["security_logs"]) == 8


# --------------------------------------------------------------------------
# 5. 내 수수료 화면
# --------------------------------------------------------------------------
def body_of(said) -> tuple:
    """화면에서 바탕 틀을 뺀 본문만. 거절이면 번호만 남긴다."""
    code, html = said
    if code != 200:
        return code, ""
    start = html.index('<div class="foms-mc">')
    depth = 0
    for tag in re.finditer(r"<(/?)div\b", html[start:]):
        depth += -1 if tag.group(1) else 1
        if depth == 0:
            return code, html[start:start + tag.end()]
    raise AssertionError("본문이 닫히지 않았다")


@pytest.mark.parametrize("tax", ("NONE", "WITHHOLD_3_3", "VAT_10"))
def test_my_page_same(app, still, monkeypatch, tax):
    """본인 · 대신 보는 회계 · 볼 수 없는 사람이 달 · 기준 · 주문을 바꿔 가며 연 화면."""
    def story(home):
        seeded = plant(tax)
        ids, fl = seeded["ids"], seeded["fl"]
        desk = user("영업", "STAFF", "SALES")
        crowd = {"본인": fl, "회계": seeded["boss"], "영업": desk, "협력사": partner_user("가짜", "SALES")}
        asks = {who: web(app, uid) for who, uid in crowd.items()}

        def look(who, query=""):
            return body_of(asks[who](f"/my-commission?{query}", base="/erp"))
        months = ("", "month=2030-01", "month=2030-02", "month=2030-03", "month=2030-04", "month=2030-05", "month=x", "month=2030-02&basis=x",
                  "month=2030-03&basis=measurement", "month=2030-01&basis=measurement", "basis=measurement", *(f"order={ids[key]}" for key in ("라홈", "하우드 전", "시공일 없음", "실측 빈글")),
                  "order=9999", "order=x", f"order={ids['라홈']}&month=2030-04")
        out: dict = {"마감 전": {query: look("본인", query) for query in months}}
        out["회계"] = {query: look("회계", query) for query in (
            "", f"user_id={fl}", f"user_id={fl}&month=2030-03&basis=measurement", "user_id=999", f"user_id={desk}")}
        out["남"] = [look("영업"), look("영업", f"user_id={fl}"), look("협력사"), web(app)("/my-commission", base="/erp")[0]]
        assert "오류" not in close(home, fl, "2030-02")
        change(ids["라홈"], lambda sd: sd["items"].append({"product_name": "나중 품목", "price": 50_000}))
        change(ids["네이버"], deleted_at="2030-04-02")
        out["3월"] = close(home, fl, MONTH)
        step(lambda: home("closing").closing_payload(home("closing").mark_paid(db_session, 1, actor_user_id=1)))
        out["마감 뒤"] = {query: look("본인", query) for query in months}
        out["회계 마감 뒤"] = look("회계", f"user_id={fl}&month=2030-02")
        return out

    said = twice(monkeypatch, story)["답"]
    before, after = said["마감 전"], said["마감 뒤"]
    assert {code for code, _ in [*before.values(), *after.values()]} == {200}
    now = before["month=2030-03"][1]
    for text in ("이번 10일 받을 돈", "출고가 2,500,123 − 시공비 1,000,000 − 차감 100,034", "57,824원", "요율 정하는 중", "시공비 기다림",
                 "가짜 안방장", "배송", "a.png", "출고가가 아직 없어요.", "아직 마감 전이라 바뀔 수 있어요."):
        assert text in now, text
    assert "실측분 — 마감 전 줄은 예상이에요" in before["month=2030-03&basis=measurement"][1]
    assert "2월 시공 완료분" in before[next(key for key in before if key.startswith("order=") and "month" not in key)][1]
    assert ("세금 빼고" in now, "부가세 더해" in now) == {"NONE": (False, False), "WITHHOLD_3_3": (True, False), "VAT_10": (False, True)}[tax]
    assert [code for code, _ in said["회계"].values()] == [404, 200, 200, 404, 404]
    assert FL in said["회계"][next(key for key in said["회계"] if key.startswith("user_id=") and "&" not in key and key != "user_id=999")][1]
    assert [code[0] if isinstance(code, (list, tuple)) else code for code in said["남"]] == [403, 403, 302, 302]
    assert "확정" in after["month=2030-03"][1] and "지급 완료" in after["month=2030-02"][1]
    assert any(line["kind"] == "ADJUST" for line in said["3월"]["lines"]) and "조정" in after["month=2030-03"][1]
    assert "pending" not in after["month=2030-01"][1] and "아직 마감 전" not in after["month=2030-01"][1]
    assert said["회계 마감 뒤"][0] == 200


def test_order_detail_same():
    odd = (*SHAPES, {"items": [{"product_name": " ", "quantity": "2", "price": "1,000", "spec_rows": [{"w": 1, "d": 2, "h": 3}]}, "글"],
                     "payment": {"free_input": "50,000"}}, {"drawing_current_files": [*DRAWINGS, {}, {"key": ""}, {"key": "orders/drawings/c"}]})
    for shape in odd:
        want, got = (answer(home("statement_detail").build_order_detail, copy.deepcopy(shape)) for home in (old, new))
        assert got == want
    for detail, frozen in itertools.product((None, {}, {"shipping_price": None}, {"shipping_price": 5}), (None, 5, 6, "5", "글")):
        want, got = (home("statement_detail").shipping_changed(detail, frozen) for home in (old, new))
        assert got == want
    assert new("statement_detail").shipping_changed({"shipping_price": 5}, 6) is True


# --------------------------------------------------------------------------
# 6. 차감 알림
# --------------------------------------------------------------------------
def test_deduction_notice_same(app, still, monkeypatch):
    """차감이 생기거나 취소될 때 프리랜서에게 남는 알림과 나가려던 푸시."""
    def story(home):
        seeded = plant()
        note, order_id, fl = home("deduction_notify"), seeded["ids"]["라홈"], seeded["fl"]
        quit_ = freelancer("그만둔가짜")
        db_session.get(crew.User, quit_).is_active = False
        db_session.commit()
        tell = lambda entry, voided=False, number=order_id: note.notify_freelancer_deduction(  # noqa: E731
            db_session, number, entry, voided=voided, actor_user_id=seeded["boss"])
        out = [tell(cut(fl)), tell(cut(fl), True), tell(cut(str(fl), "글", reason=None)), tell(cut(fl), number=seeded["ids"]["이름 없음"]),
               tell("글"), tell(cut(fl, department="CS")), tell(cut("글")), tell(cut(None)), tell(cut(seeded["boss"])), tell(cut(999)),
               tell(cut(quit_)), tell(cut(fl), number=9_999)]
        with broken_commit(SQLAlchemyError("꾸민 고장")):
            out.append(tell(cut(fl)))
        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(note, "enqueue_push_for_notification", boom(RuntimeError("꾸민 고장")))
            out.append(tell(cut(fl)))
        return out

    seen = twice(monkeypatch, story, still)
    assert seen["답"] == [1, 1, 1, 1] + [0] * 9 + [1]
    assert [kind for kind, _number in seen["밖으로"]] == ["푸시"] * 4
    told = [row["message"] for row in seen["저장"]["notifications"]]
    assert told[:2] == ["라홈고객 주문에 차감 100,001원이 생겼어요 — 가짜 재방문", "라홈고객 주문 차감 100,001원이 취소됐어요"]
    assert len(told) == 5 and plain(told[3]).startswith("#")
