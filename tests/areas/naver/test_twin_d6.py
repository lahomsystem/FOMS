"""연결 줄을 집마다 한 줄로 묶은 답과 상품주문 표가 옛 코드와 같은지 견준다. 줄의 차례와 칸의 차례까지 본다."""

from __future__ import annotations

import copy
import random
from collections.abc import Callable
from typing import Any

import pytest

from db import db_session
from foms.web.admin import naver_ingest
from models import ExternalOrderLink, Order
from tests.areas.naver import samples
from tests.support.naver_twin import DB

AT = "2026-09-09T01:00:00"
CLAIMS = [
    None, None, None, None, "CANCEL_REQUEST", "CANCELING", "CANCEL_DONE", "CANCEL_REJECT", "RETURN_REQUEST",
    "COLLECTING", "COLLECT_DONE", "RETURN_DONE", "RETURN_REJECT", "EXCHANGE_REQUEST", "EXCHANGE_DONE",
]
SENT: list[dict[str, Any] | None] = [
    None, None, None, {}, {"dispatched_at": AT}, {"dispatched_at": AT}, {"place_confirmed_at": AT},
    {"canceled_at": AT}, {"canceled_at": AT, "cancel_scope": "partial"}, {"canceled_at": AT, "cancel_scope": "household"},
]
RETURNED: list[dict[str, Any] | None] = [
    None, None, None, {}, {"requested_at": AT}, {"requested_at": AT, "approved_at": AT},
    {"requested_at": AT, "approve_skipped_reason": "보류 중이라 승인하지 않음"},
    {"requested_at": AT, "approved_at": AT, "approve_skipped_reason": "지난 까닭"},
    {"approve_skipped_reason": "접수하지 않은 줄"}, {"requested_at": AT, "rejected_at": AT},
    {"failed_at": AT, "failed_reason": "네이버가 거절"},
]
CANCELED: list[dict[str, Any] | None] = [
    None, None, None, {}, {"superseded_at": AT, "superseded_status": "CANCEL_REQUEST", "superseded_note": "손님이 먼저 냄"},
    {"superseded_at": AT}, {"superseded_at": AT, "approved_at": AT}, {"superseded_status": "CANCEL_REQUEST"},
]


def _dress(pick: random.Random, one: ExternalOrderLink) -> None:
    """원본과 처리 기록에 종류 · 발송일 · 보류 · 기한 · 수량 · 쿠폰을 고루 넣는다."""
    raw = copy.deepcopy(one.raw_snapshot)
    product = raw["productOrder"]
    product.update(
        productClass=pick.choice([None, "단일상품", "추가구성상품", "추가구성상품"]),
        placeOrderStatus=pick.choice(["NOT_YET", "OK"]), quantity=pick.choice([1, 2, None]),
        productOption=pick.choice(["색상: 흰색 / 길이: 240cm", None]),
        shippingDueDate=pick.choice([None, "2026-09-20T23:59:59.0+09:00", "2026-09-18T23:59:59.0+09:00"]),
        initialPaymentAmount=pick.choice([None, 100000]), remainPaymentAmount=pick.choice([None, 100000, 40000]),
        initialQuantity=pick.choice([None, 2]), remainQuantity=pick.choice([None, 1, 2]))
    if pick.random() < 0.3:
        product.update(productDiscountAmount=5000, sellerBurdenDiscountAmount=3000, productProductDiscountAmount=2000)
    if pick.random() < 0.15:
        product["productOrderStatus"] = "PURCHASE_DECIDED"
        one.product_order_status = pick.choice([None, "PURCHASE_DECIDED"])
    if pick.random() < 0.25:
        raw["delivery"] = {"sendDate": "2026-09-08T10:00:00.0+09:00"}
    if product.get("claimType") and pick.random() < 0.2:
        raw[product["claimType"].lower()]["holdbackStatus"] = "HOLDBACK"
    one.raw_snapshot = raw if pick.random() > 0.04 else pick.choice([{}, {"productOrder": None}])
    one.place_order_status = pick.choice([None, "NOT_YET", " ok ", "OK"])
    marks = {"fulfillment": pick.choice(SENT), "return": pick.choice(RETURNED), "cancel": pick.choice(CANCELED)}
    one.triage_state = pick.choice([None, *[copy.deepcopy(marks)] * 5])


def _fill(seed: int, houses: int) -> None:
    """집 여럿을 심는다. 주문이 붙은 줄과 안 붙은 줄이 한 집에 섞인다."""
    pick = random.Random(seed)
    for number in range(houses):
        spec = pick.choice([None, {"items": []}, {"items": [{"spec_rows": [{"width": 1200}]}]}])
        owner = samples.order(data=spec)
        for item in range(pick.randint(1, 5)):
            state = pick.choice(CLAIMS)
            kind = "RETURN" if state and state.startswith("COLLECT") else (state or "CANCEL").split("_")[0]
            kind = "CANCEL" if kind == "CANCELING" else kind
            one = samples.link(owner if pick.random() < 0.6 else None, f"N-{number}", item, state, kind=kind,
                               days=number * 0.5 + pick.random(), amount=pick.choice([0, 5000, 5000, 890000, None, "9000"]))
            one.relation = pick.choice(["NEW", "ADDON", "ADDON", "REPAY"]) if pick.random() < 0.5 \
                else ["NEW", "ADDON", "REPAY"][number % 3]
            if pick.random() < 0.1:
                one.sync_status = pick.choice(["FAILED", "PENDING_REVIEW"])
            _dress(pick, one)
    db_session.commit()


def _rows(session: Any) -> list[ExternalOrderLink]:
    return session.query(ExternalOrderLink).order_by(ExternalOrderLink.created_at.desc(), ExternalOrderLink.id.desc()).all()


def _grouped(*, truncated: bool = False, orders: bool = True, **options: Any) -> Callable:
    def call(function: Callable, session: Any) -> Any:
        found = {one.id: one for one in session.query(Order)} if orders else {}
        return function(_rows(session), found, truncated=truncated, **options)
    return call


def _answers(twin: Any, name: str, calls: list[Callable]) -> list[Any]:
    """여러 번 부른 답. 똑같이 오류로 끝난 것은 견준 것으로 치지 않는다."""
    got = twin.same(samples.runner(name, calls), DB).result
    assert not [one for one in got if isinstance(one, list) and one and isinstance(one[0], str)], got
    return got


#: 자료가 비었거나 한 가지 값뿐이면 견준 것이 없는 칸.
MIXED = [
    "claim_blocking", "claim_money_back", "place_pending", "relation", "close_now", "canceled", "cancel_sendable_count",
    "canceled_partial_count", "dispatched_count", "dispatched", "dispatched_any",
    "dispatch_pending_count", "dispatch_claim_excluded_count", "dispatch_claim_locked", "promotable_count",
    "place_pending_count", "return_pending_count", "return_sendable_count", "purchase_decided_count",
    "exchange_in_flight", "return_rejectable_count", "cancel_approvable_count",
    "return_approvable_count", "cancel_approve_targets", "return_approve_targets", "return_requested_count",
    "return_approved_count", "return_awaiting_approval", "cancel_superseded", "promotable_lead_id", "shipping_due",
    "next_step", "spec_filled",
]


@pytest.mark.parametrize("seed", [1, 2, 3, 4])
def test_집마다_한_줄로_묶은_답이_같다(twin, seed):
    _fill(seed, 70)
    groups = _answers(twin, "naver_ingest:_group_queue", [_grouped(limit=99)])[0]
    assert len(groups) >= 70
    same_everywhere = [name for name in MIXED if len({repr(group[name]) for group in groups}) < 2]
    assert not same_everywhere


def test_상한과_잘림과_주문을_안_읽은_때가_같다(twin):
    _fill(5, 55)
    got = _answers(twin, "naver_ingest:_group_queue", [
        _grouped(), _grouped(limit=99), _grouped(limit=99, truncated=True), _grouped(limit=0), _grouped(limit=3),
        _grouped(limit=99, orders=False), _grouped(limit=99, orders=False, orders_loaded=False),
        lambda function, _session: function([], {}, truncated=True),
        lambda function, _session: function([], {}, truncated=False),
    ])
    whole = len(got[1])
    assert [len(one) for one in got] == [50, whole, whole - 1, 0, 3, whole, whole, 0, 0]
    assert {group["next_step"] for group in got[5]} == {"주문 만들기", "규격 입력"}
    assert {(group["next_step"], group["spec_filled"]) for group in got[6]} == {("", None)}


def _house(*lines: dict[str, Any]) -> None:
    """상품주문의 처리 기록 · 원본 칸 · 연결 줄 칸을 하나하나 정한 집."""
    for item, line in enumerate(lines):
        one = samples.link(None, "N-1", item, line.get("state"), kind=line.get("kind", "CANCEL"),
                           amount=line.get("amount", 5000))
        raw = copy.deepcopy(one.raw_snapshot)
        raw["productOrder"].update(line.get("product", {}))
        one.raw_snapshot, one.triage_state = raw, line.get("marks")
        one.relation = line.get("relation", "NEW")
    db_session.commit()


REQUESTED = {"return": {"requested_at": AT, "approve_skipped_reason": "보류"}}
SUPERSEDED = {"cancel": {"superseded_at": AT, "superseded_status": "CANCEL_REQUEST", "superseded_note": "손님이 먼저 냄"}}
PARTIAL = {"fulfillment": {"canceled_at": AT, "cancel_scope": "partial"}}


@pytest.mark.parametrize("lines, shown", [
    ([{"amount": 5000}, {"amount": 5000}, {"amount": 9000, "marks": PARTIAL, "state": "CANCEL_DONE"}],
     {"claim_blocking": False, "canceled": False, "dispatch_pending_count": 2, "dispatch_claim_excluded_count": 0,
      "canceled_partial_count": 1}),
    ([{}, {"state": "CANCEL_REQUEST"}],
     {"dispatch_pending_count": 1, "dispatch_claim_excluded_count": 1, "dispatch_claim_locked": False}),
    ([{"state": "CANCEL_REQUEST"}],
     {"dispatch_pending_count": 0, "dispatch_claim_excluded_count": 1, "dispatch_claim_locked": True}),
    ([{"marks": REQUESTED}, {"marks": {"return": {"requested_at": AT}}}],
     {"return_requested_count": 2, "return_awaiting_approval": [{"external_id": "P-N-1-0", "reason": "보류"}]}),
    ([{"marks": SUPERSEDED}, {"marks": {"cancel": {**SUPERSEDED["cancel"], "approved_at": AT}}}],
     {"cancel_superseded": [{"external_id": "P-N-1-0", "status": "CANCEL_REQUEST", "note": "손님이 먼저 냄"}]}),
    # 기록에 숫자가 들어 있어도 화면에는 글자로 준다.
    ([{"marks": {"return": {"requested_at": AT, "approve_skipped_reason": 7},
                 "cancel": {"superseded_at": AT, "superseded_status": 8, "superseded_note": 9}}}],
     {"return_awaiting_approval": [{"external_id": "P-N-1-0", "reason": "7"}],
      "cancel_superseded": [{"external_id": "P-N-1-0", "status": "8", "note": "9"}]}),
    ([{"relation": "REPAY"}, {"relation": "ADDON"}], {"relation": "ADDON", "close_now": False}),
    ([{"relation": "REPAY"}, {"relation": "NEW"}], {"relation": "REPAY", "close_now": False}),
    ([{"relation": "ADDON"}, {"relation": "ADDON"}], {"relation": "ADDON", "close_now": True}),
    ([{"marks": {"fulfillment": {"dispatched_at": AT}}}, {}],
     {"dispatched_count": 1, "dispatched": False, "dispatched_any": True}),
    ([{"product": {"productClass": "단일상품"}}, {"product": {"productClass": "추가구성상품"},
                                              "marks": {"fulfillment": {"dispatched_at": AT}}}],
     {"cancel_scope_gap": ["P-N-1-1"], "return_scope_gap": []}),
    ([{"product": {"productClass": "단일상품"}, "marks": {"fulfillment": {"dispatched_at": AT}}},
      {"product": {"productClass": "추가구성상품"}}],
     {"cancel_scope_gap": [], "return_scope_gap": ["P-N-1-1"]}),
])
def test_막힘과_건수를_가르는_집이_같다(twin, lines, shown):
    _house(*lines)
    group, = _answers(twin, "naver_ingest:_group_queue", [_grouped()])[0]
    assert {name: group[name] for name in shown} == shown


def test_대표는_금액이_크고_먼저_들어온_줄이다(twin):
    _house({"amount": 0}, {"amount": 9000}, {"amount": 9000})
    first, second, third = (one.id for one in db_session.query(ExternalOrderLink).order_by(ExternalOrderLink.id))
    group, = _answers(twin, "naver_ingest:_group_queue", [_grouped()])[0]
    assert (group["id"], group["promotable_lead_id"]) == (second, second)
    assert [member["id"] for member in group["members"]][0] == second
    assert sorted(group["link_ids"]) == [first, second, third]


@pytest.mark.parametrize("seed", [11, 12])
def test_상품주문_표가_같다(twin, seed):
    _fill(seed, 30)
    groups = naver_ingest._group_queue(_rows(db_session), {}, truncated=False, limit=99)
    gone = dict(groups[0], link_ids=[*groups[0]["link_ids"], 999999],
                members=[{"id": 999999, "is_lead": True}, *({"id": one["id"]} for one in groups[0]["members"])])
    asked = [*groups, gone, None, {}, {"link_ids": []}, {"link_ids": None}, {"link_ids": [groups[0]["id"]]}]
    got = _answers(twin, "naver_ingest:_member_rows",
                   [lambda function, session, one=one: function(session, copy.deepcopy(one)) for one in asked])
    assert [len(one) for one in got[-6:]] == [len(groups[0]["members"]), 0, 0, 0, 0, 0]
    rows = [row for one in got for row in one]
    for name in ("is_addon", "cancel_requested_at", "cancel_scope", "cancel_sendable", "return_sendable",
                 "product_class_known", "claim_code", "claim_blocking", "claim_money_back", "claim_pending",
                 "return_requested_at", "return_failed_at", "return_failed_reason", "is_lead", "coupon_known"):
        assert len({repr(row[name]) for row in rows}) > 1, name


def test_상품주문_한_건의_클레임_칸이_같다(twin):
    _fill(13, 40)
    ids = [one.id for one in _rows(db_session)]
    assert len(_answers(twin, "naver_ingest:_member_claim_view", [
        lambda function, session, one=one: function(session.get(ExternalOrderLink, one)) for one in ids])) == len(ids)
