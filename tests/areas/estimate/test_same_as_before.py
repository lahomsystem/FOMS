"""같은 요청들을 옛 코드와 새 코드에 보내 답 · 저장된 줄 · 주문 문서 · 기록을 글자까지 견준다."""
from __future__ import annotations

import json
import re
from datetime import datetime
from typing import Any

import pytest

from db import db_session
from foms.areas.estimate.service.order_payload import order_choice, order_payment
from foms.api.wdcalculator import blueprint as old_code
from models import Order, OrderFreelancerLink, SecurityLog, User
from tests.security.test_freelancer_screen_wdcalculator import _freelancer
from tests.support.page_parts import page_parts
from tests.support.client_helpers import client_logged_in
from wdcalculator_db import wd_calculator_session
from wdcalculator_models import Estimate, EstimateHistory, EstimateOrderMatch

API = "/api/wdcalculator"
SAVE, SEARCH, ORDERS = f"{API}/save-estimate", f"{API}/search-estimates", f"{API}/search-orders"
MATCH, UNMATCH = f"{API}/match-order", f"{API}/unmatch-order"
MINE, OTHERS, OLD_STYLE, GONE = 9001, 9002, 9003, 9004  # 주문 번호
LOOSE, ONE, BOTH, THEIRS = 1, 2, 3, 4  # 견적 번호
NOWHERE = 99999
BODY = {"totalPrice": "1417280", "finalPrice": 1300000, "estimates": [{"제품": "장롱", "price": 1417280}], "모름": None}
TIMES = re.compile(r"\d{4}-\d\d-\d\d[ T]\d\d:\d\d(:\d\d)?(\.\d+)?")

STEPS: dict[str, list[tuple]] = {
    "save": [
        ("POST", SAVE, None), ("POST", SAVE, {}), ("POST", SAVE, []), ("POST", SAVE, {"customer_name": " "}),
        ("POST", SAVE, {"customer_name": 3, "estimate_data": BODY}), ("POST", SAVE, {"customer_name": "가"}),
        ("POST", SAVE, {"customer_name": "가", "estimate_data": {}}),
        ("POST", SAVE, {"customer_name": " 홍길동 ", "estimate_data": BODY}),
        ("POST", SAVE, {"customer_name": "홍길동", "estimate_data": BODY, "order_id": str(MINE)}),
        ("POST", SAVE, {"customer_name": "홍길동", "estimate_data": BODY, "order_id": 0}),
        *[("POST", SAVE, {"customer_name": "홍길동", "estimate_data": BODY, "order_id": bad})
          for bad in ("글자", NOWHERE, GONE, OTHERS, [1])],
        ("POST", SAVE, {"customer_name": "고침", "estimate_data": [1, 2], "estimate_id": ONE}),
        ("POST", SAVE, {"customer_name": "또 고침", "estimate_data": BODY, "estimate_id": ONE, "order_id": MINE}),
        *[("POST", SAVE, {"customer_name": "고침", "estimate_data": BODY, "estimate_id": number})
          for number in (LOOSE, BOTH, THEIRS, NOWHERE, "글자")],
        ("GET", SEARCH),
    ],
    "search": [("GET", f"{SEARCH}?{query}") for query in (
        "", "customer_name=김철수", "q=이영희", "customer_name=+", "customer_name=1,417,280원", "customer_name=280",
        "customer_name=777", "customer_name=54,100",
        "customer_name=1417", "customer_name=1300000", "customer_name=0002", "customer_name=3", "customer_name=²",
        "customer_name=%25", "customer_name=장롱", "customer_name=item", "customer_name=없는사람")],
    "one": [step for number in (LOOSE, ONE, BOTH, THEIRS, NOWHERE) for step in (
        ("GET", f"{API}/estimate/{number}"), ("DELETE", f"{API}/estimate/{number}"), ("GET", f"{API}/estimate/{number}"))],
    "match": [
        ("POST", MATCH, None), ("POST", MATCH, {}), ("POST", MATCH, {"estimate_id": LOOSE}),
        *[("POST", MATCH, {"estimate_id": estimate, "order_id": order}) for estimate, order in (
            (LOOSE, MINE), (LOOSE, MINE), (ONE, OTHERS), (THEIRS, MINE), (NOWHERE, MINE), (LOOSE, NOWHERE), (LOOSE, GONE),
            (str(ONE), str(OLD_STYLE)), (True, MINE))],
        *[("GET", f"{API}/order-estimates/{order}") for order in (MINE, OTHERS, OLD_STYLE, GONE, NOWHERE)],
    ],
    "unmatch": [
        ("POST", UNMATCH, None), ("POST", UNMATCH, {}), ("POST", UNMATCH, {"estimate_id": ONE}),
        *[("POST", UNMATCH, {"estimate_id": estimate, "order_id": order}) for estimate, order in (
            (LOOSE, MINE), (BOTH, MINE), (ONE, MINE), (ONE, MINE), (THEIRS, OTHERS), (ONE, NOWHERE), (ONE, GONE))],
        ("POST", UNMATCH, {"order_id": OTHERS}), ("POST", UNMATCH, {"order_id": str(MINE)}),
    ],
    "unmatch-all": [("POST", UNMATCH, {"order_id": MINE}), ("POST", UNMATCH, {"order_id": OTHERS})],
    "orders": [("GET", f"{ORDERS}?customer_name={name}") for name in ("", "홍길동", "길", "옛이름", "김철수", "%25", "없음")],
    "page": [("GET", "/wdcalculator"), ("GET", "/wdcalculator?embedded=1&order_id=9001")],
    "made-here": [  # 프리랜서는 이 로그인에서 만든 견적을 이어서 고치고 찾고 지울 수 있다
        ("POST", SAVE, {"customer_name": "새 견적", "estimate_data": BODY}), ("GET", f"{API}/estimate/5"), ("GET", SEARCH),
        ("POST", SAVE, {"customer_name": "새 견적 고침", "estimate_data": BODY, "estimate_id": 5}),
        ("POST", MATCH, {"estimate_id": 5, "order_id": MINE}), ("GET", SEARCH), ("DELETE", f"{API}/estimate/5"),
    ],
}


def _document(name: str | None, link: int | None, **extra: Any) -> dict[str, Any]:
    return {"parties": {"customer": {"name": name, "phone": " 010-0000-0000 "}}, "meta": {"wdc_estimate_id": link, "남길 것": 1},
            "site": {"address_full": "-", "address_main": "가짜시", "address_detail": "1동"},
            "items": [{"product_name": "장롱"}, {"name": " 신발장 "}, "줄 아님", {}], **extra}


def _orders() -> list[Order]:
    common = {"received_date": "2030-01-01", "phone": "02-0", "address": "옛 주소", "product": "옛 제품", "status": "MEASURE"}
    return [
        Order(id=MINE, customer_name="홍길동", is_erp_order=True, structured_data=_document(
            "홍길동", ONE, payment={"deposit": "300,000원"}), created_at=datetime(2030, 1, 3), **common),
        Order(id=OTHERS, customer_name="옛이름", is_erp_order=True, structured_data=_document(
            "김길동", THEIRS, payments={"deposit": {"raw": "50만"}}), created_at=datetime(2030, 1, 2), **common),
        Order(id=OLD_STYLE, customer_name="홍길동", is_erp_order=False, payment_amount=70000,
              created_at=datetime(2030, 1, 1), **common),
        Order(id=GONE, customer_name="홍길동", is_erp_order=False, deleted_at=datetime(2030, 1, 5), **{**common, "status": "DELETED"}),
    ]


def _start_over(freelancer: User | None) -> None:
    """두 DB 를 처음 모습으로 돌린다. 견적과 주문의 번호는 늘 같다."""
    for model in (EstimateOrderMatch, EstimateHistory, Estimate):
        wd_calculator_session.query(model).delete()
    names = {LOOSE: "김철수", ONE: "이영희", BOTH: "홍길동", THEIRS: "김철수"}
    for number, name in names.items():
        wd_calculator_session.add(Estimate(id=number, customer_name=name, created_at=datetime(2030, 1, number),
                                           estimate_data={"totalPrice": 1000 * number + 777, "finalPrice": f"54{number}00", "items": [{"name": f"item{number}"}]}))
    wd_calculator_session.flush()
    for estimate, order in ((ONE, MINE), (BOTH, OTHERS), (BOTH, MINE), (THEIRS, OTHERS)):
        wd_calculator_session.add(EstimateOrderMatch(estimate_id=estimate, order_id=order))
        wd_calculator_session.flush()
    wd_calculator_session.commit()
    numbers = [MINE, OTHERS, OLD_STYLE, GONE]
    db_session.query(OrderFreelancerLink).filter(OrderFreelancerLink.order_id.in_(numbers)).delete()
    db_session.query(Order).filter(Order.id.in_(numbers)).delete()
    db_session.query(SecurityLog).delete()
    db_session.commit()
    db_session.add_all(_orders())
    db_session.flush()
    if freelancer:
        db_session.query(OrderFreelancerLink).filter(OrderFreelancerLink.order_id.in_(numbers)).delete()
        db_session.add(OrderFreelancerLink(order_id=MINE, user_id=freelancer.id, relation="MANAGER_PRIMARY"))
    db_session.commit()


def _fix_times() -> None:
    """방금 만든 견적의 때를 번호대로 하루씩 벌린다. 같은 초에 만든 견적은 찾기 차례가 그때그때 다르다."""
    for row in wd_calculator_session.query(Estimate).filter(Estimate.id > THEIRS):
        row.created_at = datetime(2030, 2, row.id)
    wd_calculator_session.commit()


def _state() -> str:
    wd_calculator_session.expire_all()
    db_session.expire_all()
    rows = [[{name: getattr(row, name) for name in model.__table__.columns.keys() if not name.endswith("_at")}
             for row in wd_calculator_session.query(model).order_by(model.id)]
            for model in (Estimate, EstimateHistory, EstimateOrderMatch)]
    documents = [(row.id, row.structured_data) for row in db_session.query(Order).order_by(Order.id)]
    logs = [(row.user_id, row.action, row.target_type, row.target_id, row.message, row.detail)
            for row in db_session.query(SecurityLog).order_by(SecurityLog.id)]
    return json.dumps([rows, documents, logs], ensure_ascii=False, default=str)


def _page(text: str) -> list[tuple]:
    """화면의 태그 · 속성 · 글자.

    늘 숨어 있던 '더 보기' 자리는 새 화면에 없다. 단가표를 실은 속성은 옛 화면이 따옴표를 두 번 바꿔 읽지 못하는 글이었고,
    옛 스크립트는 같은 값을 다른 자리에서 읽었다.
    """
    text = re.sub(r'<div id="savedEstimatesMoreWrap".*?</div>', "", text, flags=re.S)
    return page_parts(text.replace("&amp;quot;", "&quot;"), "wd-page")


def _run(app: Any, user: User, steps: list[tuple], freelancer: User | None) -> list[tuple]:
    _start_over(freelancer)
    client, seen = client_logged_in(app, user), []
    for method, path, *body in steps:
        response = client.open(path, method=method, **({"json": body[0]} if body and body[0] is not None else {}))
        text = TIMES.sub("때", response.get_data(as_text=True))
        seen.append((method, path, body, response.status_code, _page(text) if "wdcalculator-container" in text else text, _state()))
        _fix_times()
    return seen


@pytest.mark.parametrize("who", ["admin", "freelancer"])
@pytest.mark.parametrize("name", list(STEPS))
def test_same_answers_rows_and_records(app, wd, modes, name: str, who: str) -> None:
    freelancer = _freelancer() if who == "freelancer" else None
    if freelancer:
        user = freelancer
    else:
        user = User(username="estimate-admin", password="x", role="ADMIN", name="관리자")
        db_session.add(user)
        db_session.commit()
    user_id = user.id
    old = _run(app, user, STEPS[name], freelancer)
    modes.update(estimate="all", estimate_catalog="all")
    user = db_session.get(User, user_id)
    new = _run(app, user, STEPS[name], user if freelancer else None)
    for before, after in zip(old, new, strict=True):
        assert after == before
    assert any(row[3] == 200 for row in old)
    assert not [row[:2] for row in old if "<title>페이지를 찾을 수" in row[4]], "없는 주소를 견주고 있다"


@pytest.mark.parametrize("document", [
    None, "{", '{"parties": {"customer": {"name": "글자로 저장"}}}', {"site": "글자", "items": "글자", "parties": []},
    {"site": {"address_full": " 전체 주소 ", "address_main": "앞"}}, {"site": {"address_main": "앞", "address_detail": "-"}},
    {"site": {"address_detail": "뒤만"}}, {"site": {"address_main": "-", "address_detail": "뒤"}}, {"items": [{"name": "하나"}]},
    {"payment": {"deposit": 0}, "payments": {"deposit": "1,000"}}, {"payment": {"deposit": -5}},
    {"payment": "글자", "payments": {"deposit": {"amount": 1.9}}}, {"payment": {"deposit": True}},
], ids=lambda value: str(value)[:30])
@pytest.mark.parametrize("is_erp", [True, False], ids=["erp", "old"])
def test_order_values_are_the_same(document: Any, is_erp: bool) -> None:
    order = Order(id=1, customer_name="홍길동", phone=None, address="옛 주소", product=None, status="AS", received_date="",
                  is_erp_order=is_erp, payment_amount=500, structured_data=document)
    assert order_choice(order) == old_code._build_order_match_payload(order)
    assert order_payment(order) == old_code._build_order_payment_payload(order)
