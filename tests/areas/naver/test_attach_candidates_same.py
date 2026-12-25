"""붙일 주문 찾기와 옛 네이버 주문의 사실이 옛 코드와 같은지 견준다.

집 여럿을 씨앗이 정해진 난수로 심고, 옛 함수와 새 함수에 같은 자료를 넣는다.
"""

from __future__ import annotations

import copy
import datetime as dt
import random
from collections.abc import Callable
from typing import Any, NamedTuple

import pytest

from db import db_session
from foms.services.integrations.naver_commerce.mapping import group_key_text
from models import ExternalOrderLink, Order
from tests.support.naver_twin import DB, NOW, pair

CANDIDATES = "order_candidates:"
NAMES = ["김보기", "★김보기", "김보기님", "김보기희", "박다른", "이또다"]
PHONES = ["01011112222", "01033334444", "01055556666", ""]
ADDRESSES = [
    "서울시 강남구 테헤란로 152 101동 1001호",
    "서울 강남구 테헤란로 152, 101동 1001호 (역삼동)",
    "서울시 강남구 테헤란로 152 102동 303호",
    "경기도 성남시 분당구 판교로 256번길 7 3동 201호",
    "",
]
CLAIMS: list[tuple[str, str] | None] = [
    None, None, None,
    ("CANCEL", "CANCEL_REQUEST"), ("CANCEL", "CANCELING"), ("CANCEL", "CANCEL_DONE"), ("CANCEL", "CANCEL_REJECT"),
    ("RETURN", "RETURN_REQUEST"), ("RETURN", "COLLECTING"), ("RETURN", "RETURN_DONE"), ("RETURN", "RETURN_REJECT"),
    ("EXCHANGE", "EXCHANGE_REQUEST"), ("EXCHANGE", "EXCHANGE_DONE"),
]
BLOCK = {"CANCEL": "cancel", "RETURN": "return", "EXCHANGE": "exchange"}


def _days_ago(days: float) -> dt.datetime:
    """견줌 틀이 멈춰 둔 시각에서 며칠 전."""
    return NOW.replace(tzinfo=None) - dt.timedelta(days=days)


def _claim(pick: random.Random, product_order: dict[str, Any]) -> dict[str, Any]:
    """상품주문에 클레임을 하나 붙이고, 원본에 함께 실릴 덩이를 돌려준다."""
    chosen = pick.choice(CLAIMS)
    if chosen is None:
        return {}
    kind, status = chosen
    product_order.update(claimType=kind, claimStatus=status)
    if status.endswith("_DONE"):
        product_order["productOrderStatus"] = {"CANCEL": "CANCELED", "RETURN": "RETURNED"}.get(kind, "EXCHANGED")
    block = {
        "claimStatus": status,
        f"{BLOCK[kind]}Reason": "INTENT_CHANGED",
        f"{BLOCK[kind]}DetailedReason": pick.choice(["마음이 바뀌었어요", "사이즈가 달라요", ""]),
        "claimRequestDate": "2026-09-10T10:00:00.0+09:00",
        f"{BLOCK[kind]}CompletedDate": pick.choice(["2026-09-11T09:00:00.0+09:00", "2026-09-12T18:30:00.0+09:00", None]),
        "refundExpectedAmount": pick.choice([None, 10000, 250000]),
        "refundStandbyStatus": pick.choice([None, "환불완료"]),
    }
    return {BLOCK[kind]: block}


def _snapshot(pick: random.Random, order_no: str, item_no: str) -> Any:
    """네이버 원본 한 건. 가끔 비었거나 칸이 빠진 원본을 준다."""
    if pick.random() < 0.06:
        return pick.choice([{}, {"order": {"orderId": order_no}}, {"productOrder": None}])
    product_order: dict[str, Any] = {
        "productOrderId": item_no,
        "productName": "보기 붙박이장",
        "productOrderStatus": pick.choice(["PAYED", "PAYED", "DELIVERING"]),
        "placeOrderStatus": "OK",
        "totalPaymentAmount": pick.choice([0, 15000, 890000, "120000", None]),
        "shippingAddress": {"name": pick.choice(NAMES), "tel1": pick.choice(PHONES),
                            "baseAddress": pick.choice(ADDRESSES), "detailedAddress": ""},
    }
    snapshot = {
        "order": {"orderId": order_no, "ordererName": pick.choice(NAMES), "ordererTel": pick.choice(PHONES)},
        "productOrder": product_order,
        **_claim(pick, product_order),
    }
    if pick.random() < 0.25:
        snapshot["delivery"] = {"sendDate": "2026-09-08T10:00:00.0+09:00"}
    return snapshot


def _triage(pick: random.Random) -> dict[str, Any] | None:
    """연결 줄 상태. 발송 · 반품 요청 · 다시 읽은 때를 섞는다."""
    return pick.choice([
        None,
        {},
        {"fulfillment": {"dispatched_at": "2026-09-09T01:00:00"}},
        {"claim_sync": {"refreshed_at": "2026-09-13T01:00:00"}},
        {"claim_sync": {"refreshed_at": "2026-08-01T01:00:00"}, "fulfillment": "깨진 값"},
        {"fulfillment": {"return_requested_at": "2026-09-12T01:00:00"}},
        {"return_request": {"requested_at": "2026-09-12T01:00:00", "state": "REQUESTED"}},
    ])


def _order(pick: random.Random) -> Order:
    """우리 주문 하나. 휴지통 · 초안 · 오래된 주문이 섞인다."""
    phone = pick.choice(PHONES)
    order = Order(
        received_date="2026-09-01", customer_name=pick.choice(NAMES), phone=phone, erp_phone_digits=phone,
        address=pick.choice(ADDRESSES), product="붙박이장", manager_name=pick.choice([None, " 담당 ", ""]),
        status=pick.choice(["RECEIVED", "RECEIVED", "MEASURE", "COMPLETED", "DELETED", "DRAFT"]),
        payment_amount=pick.choice([0, 500000]),
        created_at=_days_ago(pick.choice([1, 2, 5, 30, 179, 181, 400])),
        structured_data=pick.choice([
            None, {}, {"payments": {"deposit": 100000}, "shipping_price": 30000},
            {"payment": {"deposit_amount": "150,000"}, "items": [{"price": 500000}]},
        ]),
    )
    if order.status == "DELETED":
        order.deleted_at = "2026-09-05 10:00:00"
        order.original_status = "RECEIVED"
    db_session.add(order)
    db_session.flush()
    return order


def _household(pick: random.Random, number: int, order: Order | None) -> list[ExternalOrderLink]:
    """네이버 주문 한 건에 든 상품주문 하나에서 셋."""
    links = []
    relation = pick.choice(["NEW", "NEW", "REPAY", "REPAY", "ADDON"]) if order is not None else None
    for item in range(pick.randint(1, 3)):
        order_no, item_no = f"N-{number}", f"P-{number}-{item}"
        snapshot = _snapshot(pick, order_no, item_no)
        link = ExternalOrderLink(
            channel="NAVER", external_id=item_no, external_order_no=pick.choice([order_no, order_no, None]),
            sync_status="LINKED" if order is not None else "COLLECTED", raw_snapshot=snapshot,
            order_id=order.id if order is not None else None, triage_state=_triage(pick),
            group_key=group_key_text(snapshot), created_at=_days_ago(pick.choice([1, 3, 10])),
        )
        if relation is not None:
            link.relation = relation
        db_session.add(link)
        links.append(link)
    db_session.flush()
    return links


def _fill(seed: int, count: int) -> tuple[list[Order], list[ExternalOrderLink]]:
    """주문 여럿과 거기 붙은 집, 아직 안 붙은 집 다섯을 심는다."""
    pick = random.Random(seed)
    orders = [_order(pick) for _ in range(count)]
    number, attached = 0, []
    for order in orders:
        for _ in range(pick.choice([0, 1, 2, 3])):
            number += 1
            attached += _household(pick, number, order)
    loose = []
    for _ in range(5):
        number += 1
        loose += _household(pick, number, None)
    db_session.commit()
    return orders, pick.sample(loose, 4) + attached[:3]


@pytest.fixture(params=range(6))
def shop(app, request) -> tuple[list[Order], list[ExternalOrderLink]]:
    """씨앗마다 다르게 채운 가게."""
    return _fill(request.param, 12)


class _Link(NamedTuple):
    """부를 때마다 DB 에서 다시 읽을 연결 줄."""

    key: int


Calls = list[tuple[tuple[Any, ...], dict[str, Any]]]


def _all_of(name: str, calls: Calls) -> tuple[Callable, Callable]:
    """같은 함수를 여러 번 부르고 답을 모아 돌려주는 옛 함수와 새 함수. 한 번에 견주어 시험이 빠르다."""
    def runner(function: Callable) -> Callable:
        def run(session: Any) -> list[Any]:
            def again(value: Any) -> Any:
                return session.get(ExternalOrderLink, value.key) if isinstance(value, _Link) else value
            return [copy.deepcopy(function(session, *map(again, args), **kwargs)) for args, kwargs in calls]
        return run
    old, new = pair(CANDIDATES + name)
    return runner(old), runner(new)


def test_후보_주문이_같다(twin, shop) -> None:
    _orders, links = shop
    calls: Calls = [((_Link(link.id),), options) for link in links for options in ({}, {"limit": 1, "window_days": 3})]
    seen = twin.same(_all_of("find_order_candidates", calls), DB)
    assert any(seen.result)


def test_한_집의_사실이_같다(twin, shop) -> None:
    _orders, links = shop
    twin.same(_all_of("household_facts", [((_Link(link.id),), {}) for link in links]), DB)


def test_직접_찾은_주문이_같다(twin, shop) -> None:
    orders, links = shop
    words = ["김보기", "0101111", "010-1111-2222", "테헤란로", "김", "", None, "없는사람",
             str(orders[0].id), f"#{orders[3].id}", "7"]
    calls: Calls = [((_Link(link.id),), {"query": word, "limit": limit})
                    for link in (links[0], links[-1]) for word in words for limit in (10, 2)]
    seen = twin.same(_all_of("search_orders_for_attach", calls), DB)
    assert any(answer["rows"] for answer in seen.result)


def test_주문의_네이버_사실이_같다(twin, shop) -> None:
    orders, links = shop
    ids = [order.id for order in orders]
    options: list[dict[str, Any]] = [
        {}, {"with_approve": True}, {"relations": ("NEW",)}, {"relations": ("REPAY", "ADDON")},
        {"exclude_link_ids": {link.id for link in links}, "with_approve": True}]
    twin.same(_all_of("_naver_facts", [((ids,), option) for option in options] + [(([],), {})]), DB)


def test_옛_주문의_사실이_같다(twin, shop) -> None:
    orders, links = shop
    calls: Calls = [((order.id,), {"exclude_link_ids": {links[-1].id}, "since_at": since})
                    for order in orders for since in (None, _days_ago(2), _days_ago(20))]
    calls += [((wrong,), {"exclude_link_ids": set()}) for wrong in ("글자", None, 0, 999999)]
    twin.same(_all_of("origin_facts", calls), DB)


@pytest.mark.parametrize("seed", [11, 12, 13])
def test_정리할_옛_주문이_같다(app, twin, seed) -> None:
    _fill(seed, 60)
    seen = twin.same(_all_of("pending_origin_cleanup", [((), {"limit": 20}), ((), {"limit": 1})]), DB)
    assert seen.result[0]["count"] > 1


def test_걸린_까닭이_같다(app) -> None:
    pick = random.Random(3)
    old, new = pair(CANDIDATES + "_search_reason")
    for order in [_order(pick) for _ in range(20)]:
        for text in ("김보기", "테헤란로", str(order.id), "없는 말"):
            for digits in ("01011112222", "", "7", str(order.id)):
                assert old(order, text=text, digits=digits) == new(order, text=text, digits=digits)
