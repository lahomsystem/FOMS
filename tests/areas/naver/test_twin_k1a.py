"""주문 고치기 화면의 네이버 창에 보일 값과 거기서 누른 표시의 저장이 옛 코드와 같은지 견준다."""

from __future__ import annotations

import itertools
import json
import random
from typing import Any

import pytest
from sqlalchemy import event

from db import db_session
from foms.areas.naver_dock.queries.dock_links import links_of_order
from models import ExternalOrderLink, Order, SecurityLog, User
from tests.areas.naver.samples import link, order, runner
from tests.areas.naver.shop import fill
from tests.support.naver_twin import DB, same_answer

DOCK = "dock:build_dock_payload"
STATE = "naver_ingest:naver_ingest_dock_state"
CLAIMS = [(None, "CANCEL"), ("CANCEL_DONE", "CANCEL"), ("CANCEL_REQUEST", "CANCEL"), ("CANCEL_REJECT", "CANCEL"),
          ("RETURN_DONE", "RETURN"), ("COLLECTING", "RETURN"), ("RETURN_REJECT", "RETURN"),
          ("EXCHANGE_DONE", "EXCHANGE")]
OPTIONS = ["", "색상: 화이트 / 사이즈: 가로 240cm", "제품명: 보기장 1200 / 색상: 오크", "길이: 30cm", "문짝 여닫이"]
NAMES = ["보기 붙박이장", "길이추가 10cm", "서랍 추가", "", None]
COUPONS: list[list[dict[str, Any]]] = [
    [{"couponClassCode": code, "couponDiscountAmount": won, "naverBurdenRatio": ratio}]
    for code, won, ratio in [
        ("NMP_PRD_DCNT", 12000, 0), ("NMP_PRD_DUP_DCNT", 5000, 100), ("NMP_PRD_DCNT", 3000, 40),
        ("모르는 종류", 7000, None), ("NMP_PRD_DCNT", 0, 0)]]


def _dress(pick: random.Random, row: ExternalOrderLink, siblings: list[str]) -> None:
    """연결 줄 하나의 원본에 상품 · 받는 사람 · 쿠폰 · 결제를 채우고 눌러 둔 표시를 심는다."""
    raw = json.loads(json.dumps(row.raw_snapshot))
    item = raw["productOrder"]
    item.update(productName=pick.choice(NAMES), productOption=pick.choice(OPTIONS),
                quantity=pick.choice([None, 1, 2, 3, "2"]), sellerProductCode=pick.choice(["", "S-1"]),
                productClass=pick.choice(["단일상품", "조합형옵션상품", "추가구성상품", "추가구성상품", None]),
                totalPaymentAmount=pick.choice([None, 0, 10000, 250000, 250000]),
                productDiscountAmount=pick.choice([0, 1000]),
                shippingMemo=pick.choice(["", "문 앞", "문 앞", "전화 주세요"]),
                appliedCoupons=pick.choice([None, [], *COUPONS, COUPONS[0] + COUPONS[3], COUPONS[1] + COUPONS[2]]))
    item["shippingAddress"].update(name=pick.choice(["", "홍길동", "김철수"]), tel2=pick.choice(["", "0299990000"]))
    raw["order"].update(ordererName=pick.choice(["", "홍길동", "이영희"]),
                        paymentDate=pick.choice(["", "2026-09-10T11:22:33.000+09:00"]),
                        paymentMeans=pick.choice(["", "신용카드", "계좌이체"]))
    row.raw_snapshot = pick.choice([raw] * 12 + [None, {}, {"order": 3}])
    row.triage_state = pick.choice([None, {}, {"checked": True}, {"checked": False, "assigned_main": "COMMON"},
                                    {"assigned_main": pick.choice(siblings)}])
    row.reviewed_at = pick.choice([None, row.created_at])


def _houses(pick: random.Random, number: int) -> int:
    """네이버 주문이 하나에서 셋 붙은 우리 주문. 우리 주문 번호를 준다."""
    extra = [{"relation": "REPAY", "amount": 100}, {"relation": "ADDON", "amount": 70}, {"amount": "글자"}, 3]
    owner = order(data=pick.choice([None, {}, {"pricing": {"extra_payments": extra}}]))
    rows = []
    for house in range(pick.choice([1, 1, 2, 3])):
        relation = "NEW" if house == 0 else pick.choice(["ADDON", "REPAY", "REPAY"])
        claims = pick.choice([CLAIMS[:1], CLAIMS[:2], CLAIMS[1:2], CLAIMS])
        for item in range(pick.randint(1, 4)):
            state, kind = pick.choice(claims)
            rows.append(link(owner, f"N-{number}-{house}", item, state, kind=kind, relation=relation))
            rows[-1].external_order_no = pick.choice([rows[-1].external_order_no] * 6 + [None])
    for row in rows:
        _dress(pick, row, [one.external_id for one in rows])
    return owner.id


@pytest.fixture()
def shown(app, twin, monkeypatch):
    """주문 번호와 보는 사람을 주면 한꺼번에 견주고, 새 코드가 보일 값들을 준다."""
    monkeypatch.setenv("FOMS_NAVER_WORKBENCH_ENABLED", "true")
    monkeypatch.setenv("FOMS_NAVER_WORKBENCH_COHORT", "all")

    def show(asked: list[tuple[int, int | None]]) -> list[Any]:
        def ask(order_id: int, viewer_id: int | None) -> Any:
            def call(function: Any, session: Any) -> Any:
                viewer = session.get(User, viewer_id) if viewer_id else None
                with app.test_request_context("/edit/1"):
                    answer = function(session, session.get(Order, order_id), viewer=viewer)
                # 칸 차례까지 견주도록 글로도 남긴다.
                return [answer, json.dumps(answer, ensure_ascii=False)]
            return call
        answers = twin.same(runner(DOCK, [ask(*one) for one in asked]), DB).result
        assert all(isinstance(answer[1], str) and not isinstance(answer[0], str) for answer in answers), answers
        return [answer[0] for answer in answers]
    return show


def _viewers() -> list[int | None]:
    users = [User(username=f"k1a_{role}", password="x", name="홍길동", role=role, is_active=True)
             for role in ("ADMIN", "MANAGER", "STAFF", " admin ")]
    db_session.add_all(users)
    db_session.flush()
    return [None, *(user.id for user in users)]


@pytest.mark.parametrize("seed", range(3))
def test_네이버_창에_보일_값이_같다(shown, seed: int) -> None:
    pick = random.Random(seed)
    viewers = _viewers()
    orders = [_houses(pick, number) for number in range(60)]
    empty = order().id
    db_session.commit()
    seen = shown([(number, pick.choice(viewers)) for number in orders] + [(empty, viewers[1])])
    assert seen.pop() is None
    # 자료가 갈래를 모두 지났는지 본다.
    assert {one["claim_code"] for one in seen} >= {"partial", "alive"}
    assert {len(one["order_nos"]) for one in seen} >= {1, 2, 3}
    assert {(one["coupon_view"] or {}).get("tone") for one in seen} >= {None, "ours", "naver", "unknown"}
    assert any(one["coupon_discount"] and one["coupon_seller_burden"] for one in seen) and any(one["width_hints"] for one in seen)
    assert {bool(one["workbench_url"]) for one in seen} == {True, False}
    assert {one["orderer_differs"] for one in seen} == {True, False}
    assert any("\n" in one["shipping_memo"] for one in seen) and any(one["extra_payment_count"] for one in seen)
    rows = [row for one in seen for row in one["rows"]]
    assert {row["role"] for row in rows} == {"main", "addon"} and {row["superseded"] for row in rows} == {True, False}


def test_본품이_없거나_원본을_못_읽은_주문도_같다(shown) -> None:
    pick = random.Random(7)
    cases = []
    for number, amounts in enumerate([[None, 0], [5000, 90000, 90000], [None]]):
        owner = order()
        for item, amount in enumerate(amounts):
            row = link(owner, f"N-{number}", item, amount=amount)
            _dress(pick, row, ["P-1"])
            raw = json.loads(json.dumps(row.raw_snapshot or {})) or {"order": {}, "productOrder": {}}
            raw["productOrder"].update(productClass="추가구성상품", totalPaymentAmount=amount)
            row.raw_snapshot = raw
        cases.append((owner.id, None))
    broken = order()
    for item in range(2):
        row = link(broken, "N-9", item)
        row.raw_snapshot, row.external_order_no = None, None
    db_session.commit()
    seen = shown([*cases, (broken.id, _viewers()[1])])
    assert [[row["role"] for row in one["rows"]] for one in seen[:3]] == [
        ["main", "addon"], ["addon", "main", "addon"], ["main"]]
    assert seen[3]["order_no"] == "" and seen[3]["coupon_view"]["tone"] == "unknown"


def test_아무렇게나_심은_가게에서도_같다(shown) -> None:
    orders, _loose = fill(11, 25)
    shown([(one.id, None) for one in orders])


def test_쿠폰을_보이는_값이_같다() -> None:
    kinds = [{"class_code": code, "discount_amount": won, "naver_burden_ratio": ratio, "seller_burden_amount": ours}
             for code, won, ratio, ours in itertools.product(
                 ["NMP_PRD_DCNT", None], [None, 0, 1, 12000], [None, 0, 40, 100], [None, 0, 1, 1800])]
    sets = [[], [{}], *([one] for one in kinds), *(list(pair) for pair in itertools.combinations(kinds[::3], 2))]
    def ask(coupons: list[dict[str, Any]], known: bool) -> Any:
        return lambda function, _session: function(json.loads(json.dumps(coupons)), known=known)

    calls = [ask(coupons, known) for coupons, known in itertools.product(sets, [True, False])]
    answers = same_answer(runner("coupon_view:build_coupon_view", calls), None).result
    assert {answer["tone"] if answer else None for answer in answers} == {None, "ours", "naver", "unknown"}


def _state_link(before: Any) -> tuple[ExternalOrderLink, int]:
    """표시를 저장할 줄. 같은 주문의 줄 하나와 다른 주문의 줄 하나도 함께 심는다."""
    user = User(username="k1a", password="x", name="홍길동", role="STAFF", is_active=True)
    db_session.add(user)
    owner = order()
    row = link(owner, "N-1", 0)
    row.triage_state = before
    link(owner, "N-1", 1)
    link(order(), "N-2", 0)
    db_session.commit()
    return row, user.id


BEFORE = {"checked": True, "assigned_main": "COMMON", "fulfillment": {"place_confirmed_at": "2026-09-10T01:00:00"}}


@pytest.mark.parametrize(("body", "status", "error"), [
    ({"checked": True}, 200, None),
    ({"checked": False, "assigned_main": " P-N-1-1 "}, 200, None),
    ({"assigned_main": "COMMON"}, 200, None),
    ({"assigned_main": None}, 200, None),
    ({"checked": 1}, 400, None),
    ({"checked": None, "assigned_main": "P-N-1-1"}, 400, None),
    ({"checked": True, "assigned_main": "P-N-2-0"}, 400, None),
    ({"assigned_main": ""}, 400, None),
    ({"assigned_main": 5}, 400, None),
    ({}, 400, None),
    ([], 400, None),
    (["checked"], None, "TypeError"),
])
@pytest.mark.parametrize("before", [None, BEFORE, ["목록"]], ids=["표시 없음", "표시 있음", "모양이 다름"])
def test_누른_표시를_저장하는_일이_같다(twin, before: Any, body: Any, status: int | None, error: str | None) -> None:
    row, user_id = _state_link(before)
    link_id = row.id
    seen = twin.same(STATE, link_id, request={"path": "/", "method": "POST", "json": body}, user_id=user_id, error=error)
    saved = db_session.get(ExternalOrderLink, link_id, populate_existing=True).triage_state
    if status != 200:
        assert saved == before
        return
    assert seen.db and saved.get("fulfillment") == (before or {}).get("fulfillment") if before != ["목록"] else seen.db
    assert db_session.query(SecurityLog).count()
    assert all(saved[name] == (value.strip() if isinstance(value, str) else value) for name, value in body.items())


def test_없는_줄이나_주문에_안_붙은_줄도_같다(twin) -> None:
    row, user_id = _state_link(None)
    loose = link(None, "N-5", 0)
    other = link(order(), "N-6", 0)
    other.channel = "OTHER"
    db_session.commit()
    for link_id in (row.id + 999, loose.id, other.id):
        twin.same(STATE, link_id, request={"path": "/", "method": "POST", "json": {"assigned_main": "P-N-5-0"}},
                  user_id=user_id)
        assert db_session.get(ExternalOrderLink, loose.id, populate_existing=True).triage_state is None


def test_네이버가_아닌_줄은_창에도_본품_고르기에도_들지_않는다(shown, twin) -> None:
    row, user_id = _state_link(None)
    other = link(db_session.get(Order, row.order_id), "N-7", 0)
    other.channel = "OTHER"
    db_session.commit()
    link_id, order_id = row.id, row.order_id
    assert len(shown([(order_id, None)])[0]["rows"]) == 2
    twin.same(STATE, link_id, request={"path": "/", "method": "POST", "json": {"assigned_main": other.external_id}},
              user_id=user_id)
    assert db_session.get(ExternalOrderLink, link_id, populate_existing=True).triage_state is None


def test_주문에_붙은_줄은_수집한_차례로_읽는다(app) -> None:
    """SQLite 는 차례를 안 적어도 번호 차례로 주므로 나간 SQL 을 본다."""
    row, _user_id = _state_link(None)
    sent: list[str] = []

    def keep(_conn: Any, _cursor: Any, statement: str, *_rest: Any) -> None:
        sent.append(statement)

    engine = db_session.get_bind()
    event.listen(engine, "before_cursor_execute", keep)
    try:
        links_of_order(db_session, row.order_id)
    finally:
        event.remove(engine, "before_cursor_execute", keep)
    assert sent[-1].rstrip().endswith("ORDER BY external_order_links.id ASC")
