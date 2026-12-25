"""영업 수수료 시험이 함께 쓰는 준비물: 옛 코드와 새 코드에 같은 일을 시키고 답과 저장된 줄을 견준다."""
from __future__ import annotations

import copy
import importlib
from datetime import date, datetime

import pytest
from sqlalchemy import event
from sqlalchemy.orm.attributes import flag_modified

from db import db_session
from foms.services.sales_commission.settings import add_rate, load_settings, save_freelancer
from models import (
    ExternalOrderLink, Order, OrderFieldChange, OrderFreelancerLink, PartnerOrg, SalesCommissionClosing, SalesCommissionInput,
)
from tests.domains import _crew_pay_money_support as crew
from tests.domains._crew_pay_money_support import freeze, step, stored, user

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


SHAPES = (
    None, [], {}, {"items": "글"}, {"items": ITEMS}, {"items": ITEMS[:2]}, {"items": [ITEMS[2]]},
    {"items": ITEMS, "totals": {"items_total": 4_450_000, "free_input_amount": 50_000}, "payment": {"discount": 150_000}},
    {"items": ITEMS, "totals": {"items_total": 100}}, {"items": ITEMS, "payment": {"discount": 9_999_999}},
    {"totals": {"items_total": 700_000}}, {"items": [{"price": "1,234"}, "글", None, {"price": "글"}]},
    {"parties": "글", "schedule": {"measurement": "글"}}, cuts(cut(7), cut("7", "50"), cut(7, None), cut(8), cut(7, 5, department=" sales "),
                                                                    cut(7, -70_000, department="CS"), cut(7, -30_000, department=None)),
    {"settlement": "글"}, {"settlement": {"deductions": "글"}},
)


def by_name(said) -> dict:
    return {row["customer_name"]: row for row in said["rows"]}


# --------------------------------------------------------------------------
# 3. 마감 · 조정 · 내려받기
# --------------------------------------------------------------------------
def close(home, uid, month, actor=1):
    said = step(lambda: home("closing").closing_payload(home("closing").close_month(db_session, uid, month, actor_user_id=actor)))
    return said
