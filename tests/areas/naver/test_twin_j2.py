"""취소된 주문 목록 · 휴지통 판정 · 재결제 표시 · 재결제 정리가 옛 코드와 같은지 견준다."""

from __future__ import annotations

import copy
import random
from collections.abc import Callable
from typing import Any

import pytest

from db import db_session
from foms.services.integrations.naver_commerce.link_mirror import claim_mirror_values
from foms.services.integrations.naver_commerce.mapping import group_key_text
from models import ExternalOrderLink, Order, User
from tests.areas.naver.shop import PHONES, Calls, all_of, days_ago, fill
from tests.support.naver_twin import DB, pair

GHOST = "ghost_orders:"
RECONCILE = "repay_reconcile:"
EXPECTED = "naver_repay_expected"
SETTLED = "naver_repay_settled"
MARK = {"at": "2026-09-14 10:00", "by": 1, "by_name": "보기직원", "note": "다시 결제한다고 함"}
STAGES = ["RECEIVED", "MEASURE", "DRAWING", "PRODUCTION", "COMPLETED", "없는단계"]


def _snapshot(state: str | None, order_no: str, item_no: str, *, kind: str = "CANCEL",
              amount: Any = 100000, phone: str = PHONES[0]) -> dict[str, Any]:
    """클레임 상태를 정해 만든 네이버 원본."""
    product_order: dict[str, Any] = {
        "productOrderId": item_no, "productName": "보기 붙박이장", "productOrderStatus": "PAYED",
        "totalPaymentAmount": amount,
        "shippingAddress": {"name": "김보기", "tel1": phone, "baseAddress": "서울시 강남구 테헤란로 152"}}
    snapshot = {"order": {"orderId": order_no, "ordererName": "김보기", "ordererTel": phone},
                "productOrder": product_order}
    if state:
        product_order.update(claimType=kind, claimStatus=state)
        snapshot[kind.lower()] = {"claimStatus": state}
    return snapshot


def _link(order: Order | None, order_no: str, item: int, state: str | None = None, *, mirror: bool = True,
          relation: str = "NEW", days: float = 1, **options: Any) -> ExternalOrderLink:
    """연결 줄 하나. ``mirror`` 가 꺼지면 옮겨 적은 칸을 비워 둔다."""
    snapshot = _snapshot(state, order_no, f"P-{order_no}-{item}", **options)
    link = ExternalOrderLink(
        channel="NAVER", external_id=f"P-{order_no}-{item}", external_order_no=order_no,
        sync_status="LINKED" if order is not None else "COLLECTED", raw_snapshot=snapshot,
        order_id=order.id if order is not None else None, group_key=group_key_text(snapshot),
        created_at=days_ago(days))
    if order is not None:
        link.relation = relation
    if mirror:
        for name, value in claim_mirror_values(snapshot).items():
            setattr(link, name, value)
    db_session.add(link)
    db_session.flush()
    return link


def _order(status: str = "RECEIVED", *, phone: str = PHONES[0], data: Any = None, trashed: bool = False,
           amount: int = 500000) -> Order:
    """우리 주문 하나."""
    order = Order(received_date="2026-09-01", customer_name="김보기", phone=phone, erp_phone_digits=phone,
                  address="서울시 강남구 테헤란로 152", product="붙박이장", status=status, payment_amount=amount,
                  created_at=days_ago(5), structured_data=data)
    if trashed:
        order.status, order.original_status, order.deleted_at = "DELETED", status, "2026-09-05 10:00:00"
    db_session.add(order)
    db_session.flush()
    return order


def _data(*, expected: Any = None, settled: Any = None, **more: Any) -> dict[str, Any]:
    """표시가 든 주문 문서."""
    data: dict[str, Any] = {"payments": {"deposit": 100000}, **more}
    if expected is not None:
        data[EXPECTED] = expected
    if settled is not None:
        data[SETTLED] = settled
    return data


def _runner(name: str, calls: list[Callable[[Callable, Any], Any]]) -> tuple[Callable, Callable]:
    """부르는 꼴이 저마다 다른 함수를 한 번에 견주게 묶는다. 낸 오류도 답으로 담는다."""
    def make(function: Callable) -> Callable:
        def run(session: Any) -> list[Any]:
            answers = []
            for call in calls:
                try:
                    answers.append(copy.deepcopy(call(function, session)))
                except (ValueError, TypeError) as error:
                    answers.append([type(error).__name__, str(error)])
            return answers
        return run
    old, new = pair(name)
    return make(old), make(new)


@pytest.fixture(params=range(5))
def marked_shop(app, request) -> list[Order]:
    """난수 가게에 재결제 표시와 옮겨 적은 칸을 섞는다."""
    orders, _links = fill(request.param + 40, 30)
    pick = random.Random(request.param)
    for order in orders:
        extra = pick.choice([{}, {}, {EXPECTED: MARK}, {EXPECTED: MARK, SETTLED: MARK}, {SETTLED: MARK},
                             {EXPECTED: "깨진 값"}, {EXPECTED: MARK, SETTLED: []}])
        if extra:
            order.structured_data = {**(order.structured_data or {}), **extra}
    for link in db_session.query(ExternalOrderLink).all():
        if pick.random() < 0.6:
            for name, value in claim_mirror_values(link.raw_snapshot).items():
                setattr(link, name, value)
    db_session.commit()
    return orders


LIMITS: Calls = [((), {}), ((), {"limit": 2}), ((), {"limit": 0})]


def test_난수_가게의_목록이_같다(twin, marked_shop) -> None:
    twin.same(all_of(GHOST + "find_ghost_orders", LIMITS), DB)
    twin.same(all_of(GHOST + "find_partial_claim_orders", LIMITS), DB)


def test_난수_가게의_휴지통_판정이_같다(twin, marked_shop) -> None:
    keys = {link.order_id: link.group_key for link in db_session.query(ExternalOrderLink).all()}
    calls: Calls = [((order.id,), {"group_key": key})
                    for order in marked_shop for key in ("", keys.get(order.id) or "", "없는 집")]
    seen = twin.same(all_of(GHOST + "judge_order_discard", calls), DB)
    assert any(answer["applicable"] for answer in seen.result)


def _cancel_shop() -> list[Order]:
    """모두 취소된 주문을 단계 · 클레임 · 표시마다 하나씩 심는다."""
    orders = []
    claims = [("CANCEL_REQUEST", "CANCEL"), ("CANCELING", "CANCEL"), ("CANCEL_DONE", "CANCEL"),
              ("RETURN_REQUEST", "RETURN"), ("COLLECTING", "RETURN"), ("RETURN_DONE", "RETURN"),
              ("CANCEL_REJECT", "CANCEL"), ("EXCHANGE_DONE", "EXCHANGE"), ("ADMIN_CANCEL_DONE", "ADMIN_CANCEL"),
              ("모르는상태", "CANCEL")]
    marks = [{}, {"expected": MARK}, {"expected": MARK, "settled": MARK}, {"settled": MARK}, {"expected": "깨짐"}]
    number = 0
    for state, kind in claims:
        for mark in marks:
            order = _order(STAGES[number % len(STAGES)], data=_data(**mark), trashed=number % 11 == 10,
                           amount=number % 7 * 1000)
            for item in range(1 + number % 3):
                _link(order, f"C{number}", item, state, kind=kind, mirror=number % 4 != 0,
                      amount=[100000, None, "9", 0][item])
            number += 1
            orders.append(order)
    mixed = _order(data=_data())
    _link(mixed, "MIX", 0, "CANCEL_REQUEST")
    _link(mixed, "MIX", 1, "RETURN_DONE", kind="RETURN")
    twice = _order(data=_data())
    _link(twice, "TW", 0, "CANCEL_REQUEST")
    _link(twice, "TW", 1, "CANCEL_DONE")
    return [*orders, mixed, twice]


def test_모두_취소된_주문의_목록과_판정이_같다(app, twin) -> None:
    orders = _cancel_shop()
    db_session.commit()
    seen = twin.same(all_of(GHOST + "find_ghost_orders", [((), {"limit": 100}), ((), {"limit": 3})]), DB)
    assert len(seen.result[0]["rows"]) > 20
    judged = twin.same(all_of(GHOST + "judge_order_discard", [((order.id,), {}) for order in orders]), DB)
    assert {row["can_discard"] for row in judged.result} == {True, False}
    assert {row["discard_needs_reason"] for row in judged.result} == {True, False}


def _partial_shop() -> list[Order]:
    """산 집과 죽은 집이 함께 붙은 주문. 잠긴 까닭의 네 갈래를 모두 지난다."""
    houses: list[list[list[str | None]]] = [
        [["CANCEL_REQUEST", None]], [["CANCEL_DONE", None, None]],
        [["CANCEL_REQUEST"], [None]], [["CANCEL_DONE"], [None, None]],
        [["CANCEL_DONE"], [None], [None], [None]], [["CANCELING"], ["CANCEL_REQUEST"], [None]],
        [["CANCEL_REJECT"], ["CANCEL_REQUEST"]], [["CANCEL_REQUEST", None], [None]],
        [[None], [None]],
    ]
    orders = []
    for number, states in enumerate(houses):
        order = _order(STAGES[number % 3], data=_data(expected=MARK if number % 4 == 0 else None),
                       amount=1000 * number)
        for house, items in enumerate(states):
            for item, state in enumerate(items):
                _link(order, f"H{number}{house}", item, state, relation=["NEW", "REPAY", "ADDON", "NEW"][house],
                      mirror=(number + item) % 3 != 0, amount=[70000, "값", None][item])
        orders.append(order)
    trashed = _order(data=_data(), trashed=True)
    _link(trashed, "HT0", 0, "CANCEL_REQUEST")
    _link(trashed, "HT1", 0)
    return [*orders, trashed]


def test_일부만_취소된_주문의_목록과_까닭이_같다(app, twin) -> None:
    orders = _partial_shop()
    db_session.commit()
    seen = twin.same(all_of(GHOST + "find_partial_claim_orders", [((), {}), ((), {"limit": 2})]), DB)
    assert seen.result[0]["count"] >= 4
    keys = [(link.order_id, link.group_key) for link in db_session.query(ExternalOrderLink).all()]
    calls: Calls = [((order_id,), {"group_key": key}) for order_id, key in keys]
    calls += [((order.id,), {"group_key": key}) for order in orders for key in ("", "없는 집")]
    judged = twin.same(all_of(GHOST + "judge_order_discard", calls), DB)
    text = " ".join(answer["discard_block"] for answer in judged.result)
    for piece in ("이전 주문 취소 됐습니다", "집만 취소됐습니다", "건만 취소됐습니다", "외 1집"):
        assert piece in text


def test_네이버와_상관없는_주문의_판정이_같다(app, twin) -> None:
    alone = _order()
    lost = _link(_order(), "L", 0, "CANCEL_DONE")
    db_session.commit()
    twin.same(all_of(GHOST + "judge_order_discard",
                     [((alone.id,), {}), ((lost.order_id,), {}), ((999999,), {})]), DB)


def test_재결제일_수_있는_집이_같다(app, twin) -> None:
    ghost = _order(data=_data())
    _link(ghost, "G", 0, "CANCEL_DONE")
    for number, phone in enumerate([PHONES[0], PHONES[0], PHONES[1], PHONES[0]]):
        for item in range(2):
            _link(None, f"N{number}", item, "CANCEL_REQUEST" if number == 3 else None, phone=phone,
                  days=number + item, amount=[30000, "값"][item] if number == 1 else 30000)
    db_session.commit()
    seen = twin.same(all_of(GHOST + "judge_order_discard", [((ghost.id,), {})]), DB)
    assert len(seen.result[0]["repay_candidates"]) == 2
    phones = [[PHONES[0]], ["010-1111-2222", PHONES[1]], [], [""], [None], ["없음"]]
    twin.same(all_of(GHOST + "find_repay_candidate_links", [((one,), {}) for one in phones]), DB)
    rows = [{"phone": PHONES[0]}, {"phone": ""}, {"phone": PHONES[1]}]

    def attach(function: Callable, session: Any) -> dict[str, Any]:
        ghosts = {"rows": copy.deepcopy(rows)}
        function(session, ghosts)
        return ghosts
    twin.same(_runner(GHOST + "attach_repay_candidates",
                      [attach, lambda function, session: function(session, {"rows": []})]), DB)


@pytest.mark.parametrize("key", ["expected", "settled"])
@pytest.mark.parametrize("data", [None, {}, {EXPECTED: MARK, SETTLED: MARK}, {EXPECTED: "깨짐", SETTLED: 3},
                                  {EXPECTED: None, SETTLED: None, "payments": {"deposit": 1}}],
                         ids=["없음", "빔", "있음", "깨짐", "빈 값"])
def test_표시를_읽고_적고_지우는_것이_같다(app, twin, key, data) -> None:
    order_id = _order(data=data).id
    db_session.commit()
    twin.same(_runner(GHOST + f"read_repay_{key}", [lambda function, session: function(session.get(Order, order_id))]), DB)
    twin.same(_runner(GHOST + f"clear_repay_{key}", [
        lambda function, session: function(session.get(Order, order_id))] * 2), DB)
    writes = [
        lambda function, session: function(session.get(Order, order_id), actor_user_id=3, actor_name="보기", note=" 메모 "),
        lambda function, session: function(session.get(Order, order_id), actor_user_id="4", actor_name=None, note="가" * 900),
        lambda function, session: function(session.get(Order, order_id), actor_user_id=5, note=None),
        lambda function, session: function(session.get(Order, order_id), actor_user_id=5),
    ]
    for write in writes:
        twin.same(_runner(GHOST + f"set_repay_{key}", [write]), DB)


def test_예약금_안내와_정리_규칙이_같다(app) -> None:
    old, new = pair(RECONCILE + "deposit_guidance")
    for data in (None, {}, {"payments": {"deposit": 100000}}, {"payment": {"deposit_amount": "150,000"}}):
        order = Order(structured_data=data)
        for relation in ("REPAY", "ADDON", "NEW"):
            for code in ("", "all_done", "all_pending", None):
                for amount in (0, 250000, None):
                    options = {"new_amount": amount, "relation": relation, "current_claim_code": code}
                    assert old(order, **options) == new(order, **options)
    codes = ["", None, "all_done", "all_pending", "all_mixed", "some_done", "some_pending", "alive"]
    gate, policy = pair(RECONCILE + "run_gate"), pair(RECONCILE + "discard_policy")
    for code in codes:
        assert gate[0](code) == gate[1](code)
        for status in [*STAGES, "", None]:
            assert policy[0](status, claim_code=code) == policy[1](status, claim_code=code)


def test_정리_계획이_같다(app, twin) -> None:
    ids = [_order(status, data=_data()).id for status in ("RECEIVED", "MEASURE")]
    db_session.commit()
    group = {"group_key": "G", "count": 1, "link_id": 1, "alive": True}
    rows = [{"order_id": ids[number % 2], "status": ["RECEIVED", "MEASURE"][number % 2], "naver_claim_code": code,
             "naver_claim_label": "표시", "new_amount_total": 30000, "current_claim_code": code,
             "naver_groups": [group, {**group, "alive": False}], "naver_cancel_approve_groups": [group],
             "naver_return_approve_groups": None, "trashed": number == 3}
            for number, code in enumerate(["", "all_done", "all_pending", "all_done", "some_done"])]
    rows += [{"order_id": 999999}, {"order_id": None}, {"order_id": ids[0]}]

    def attach(given: list[dict[str, Any]]) -> Callable:
        def call(function: Callable, session: Any) -> list[dict[str, Any]]:
            mine = copy.deepcopy(given)
            function(session, mine)
            return mine
        return call
    seen = twin.same(_runner(RECONCILE + "attach_reconcile_plans",
                             [attach(rows), attach([]), attach([{"order_id": None}])]), DB)
    assert "reconcile" in seen.result[0][0] and "reconcile" not in seen.result[0][3]


REFUSED: list[tuple[str, dict[str, Any]]] = [
    ("모르는 길", {"fork": "ELSE"}),
    ("붙일 수 없는 관계", {"relation": "NEW"}),
    ("없는 주문", {"order_id": 999999}),
    ("확정 전", {"claim_code": "all_pending"}),
    ("확정 전 휴지통", {"claim_code": "all_mixed", "fork": "DISCARD"}),
    ("산 결제", {"claim_code": "some_done", "fork": "DISCARD", "actor_is_admin": True, "discard_reason": "까닭"}),
    ("관리자 아님", {"status": "MEASURE", "fork": "DISCARD", "discard_reason": "까닭"}),
    ("사유 없음", {"status": "MEASURE", "fork": "DISCARD", "actor_is_admin": True, "discard_reason": "  "}),
    ("휴지통 주문", {"trashed": True}),
]
PASSED: list[tuple[str, dict[str, Any]]] = [
    ("이어받기", {}),
    ("추가결제로 이어받기", {"relation": "ADDON", "claim_code": "some_done"}),
    ("접수 주문 버리기", {"fork": "DISCARD", "claim_code": "all_done"}),
    ("접수 주문 사유 적고 버리기", {"fork": "DISCARD", "discard_reason": " 다시 결제 "}),
    ("뒤 단계 버리기", {"status": "MEASURE", "fork": "DISCARD", "actor_is_admin": True, "discard_reason": "가" * 700}),
    ("누른 사람 모름", {"fork": "DISCARD", "actor_user_id": None, "discard_reason": None}),
]


def _reconcile(twin: Any, case: dict[str, Any], error: str | None) -> Any:
    """주문과 새 집을 심고 정리를 한 번 견준다."""
    user = User(username="bogi", password="x", name="보기직원", role="ADMIN")
    db_session.add(user)
    order = _order(case.pop("status", "RECEIVED"), data=_data(expected=MARK), trashed=case.pop("trashed", False))
    _link(order, "OLD", 0, "CANCEL_DONE")
    fresh = _link(None, "NEW", 0)
    _link(None, "NEW", 1)
    db_session.commit()
    options = {"link_id": fresh.id, "order_id": order.id, "relation": "REPAY", "fork": "SUCCEED",
               "actor_user_id": user.id, **case}
    return twin.same(RECONCILE + "run_reconcile", DB, error=error, **options)


@pytest.mark.parametrize(("name", "case"), REFUSED, ids=[name for name, _ in REFUSED])
def test_정리를_막는_까닭이_같다(app, twin, name, case) -> None:
    _reconcile(twin, dict(case), "ReconcileError")


@pytest.mark.parametrize(("name", "case"), PASSED, ids=[name for name, _ in PASSED])
def test_정리한_결과가_같다(app, twin, name, case) -> None:
    seen = _reconcile(twin, dict(case), None)
    assert seen.result["discarded"] is (case.get("fork") == "DISCARD")
