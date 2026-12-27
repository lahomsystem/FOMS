"""전체 내역 탭의 줄 만들기가 옛 코드와 같은지 견준다."""

from __future__ import annotations

import json
import random
from collections.abc import Callable
from types import SimpleNamespace
from typing import Any

import pytest

from foms.areas.naver.service.link_summary import summarize_snapshot
from foms.areas.naver_desk.queries import history_page
from foms.web.admin import naver_ingest
from models import OrderAssignment
from tests.areas.naver import samples, shop
from tests.support.naver_twin import DB, pair, same_answer

STATES = [None, "CANCEL_REQUEST", "CANCELING", "CANCEL_DONE", "CANCEL_REJECT", "RETURN_REQUEST", "COLLECTING",
          "COLLECT_DONE", "RETURN_DONE", "EXCHANGE_REQUEST"]
TRIAGE = [
    None,
    {},
    {"fulfillment": {"dispatched_at": "2026-09-09T01:00:00"}},
    {"fulfillment": {"dispatched_at": "2026-09-08T23:00:00", "last_error": ""}},
    {"fulfillment": {"last_error": "네이버가 거절", "last_error_at": "2026-09-09T02:00:00"}},
    {"fulfillment": {"last_error": "발송 실패", "last_error_action": "DISPATCH", "last_error_at": "못 읽는 값"}},
    {"fulfillment": {"last_error": "모르는 일", "last_error_action": "other"}},
    {"return_request": {"requested_at": "2026-09-12T01:00:00", "state": "REQUESTED"}},
]


def _raw(pick: random.Random, order_no: str, item_no: str) -> Any:
    """클레임 · 발송 · 발송기한이 고루 섞인 네이버 원본."""
    if pick.random() < 0.5:
        made = shop.snapshot(pick, order_no, item_no)
    else:
        state = pick.choice(STATES)
        made = samples.snapshot(state, order_no, item_no, kind=(state or "CANCEL").split("_")[0].replace(
            "COLLECT", "RETURN").replace("COLLECTING", "RETURN").replace("CANCELING", "CANCEL"),
            amount=pick.choice([0, 5000, 890000, None]))
        if state and state.endswith("_DONE") and pick.random() < 0.7:
            kind = state.split("_")[0].replace("COLLECT", "RETURN").lower()
            made[kind].update({f"{kind}CompletedDate": "2026-09-11T09:00:00.0+09:00",
                               "refundExpectedDate": "2026-09-20T09:00:00.0+09:00",
                               "collectCompletedDate": "2026-09-10T09:00:00.0+09:00"})
        if pick.random() < 0.4:
            made["delivery"] = {"sendDate": "2026-09-08T10:00:00.0+09:00"}
    if made.get("productOrder"):
        made["productOrder"]["placeOrderStatus"] = pick.choice(["OK", "OK", "NOT_YET"])
        made["productOrder"]["shippingDueDate"] = pick.choice(
            [None, "2026-09-01T23:59:59+09:00", "2026-12-30T23:59:59+09:00", "20260902"])
    return made


@pytest.mark.parametrize("seed", [1, 2])
def test_전체_내역_한_쪽의_줄이_같다(twin, monkeypatch, seed):
    for module in (naver_ingest, history_page):  # 쪽을 작게 해 둘째 쪽까지 견준다
        monkeypatch.setattr(module, "PAGE_SIZE", 6)
    pick = random.Random(seed)
    orders, links = shop.fill(seed, 14)
    for one in shop.db_session.query(shop.ExternalOrderLink):
        number = int((one.external_id or "P-0-0").split("-")[1])
        one.raw_snapshot = _raw(pick, f"N-{number}", one.external_id)
        one.triage_state = pick.choice(TRIAGE)
        if pick.random() < 0.15:
            one.sync_status = pick.choice(["FAILED", "PENDING_REVIEW"])
            one.failure_reason = "수집 실패"
        one.place_order_status = ((one.raw_snapshot or {}).get("productOrder") or {}).get("placeOrderStatus")
    samples.link(samples.order(trashed=True), "N-TRASH", 1, days=0)  # 휴지통 주문은 '주문 만듦'에서 빠진다
    samples.link(None, "N-ELSE", 1, days=0).channel = "OTHER"  # 다른 판매처 줄은 나오지 않는다
    mine = samples.order()
    samples.link(mine, "N-MINE", 1, days=0)
    shop.db_session.add(OrderAssignment(order_id=mine.id, domain="SALES", user_id=1, source="INITIAL_OWNER",
                                        active=True, assigned_by_user_id=1))
    shop.db_session.commit()
    filters: list[dict[str, Any]] = [
        {"status": None}, {"status": "LINKED"}, {"status": "COLLECTED"}, {"status": "FAILED"}, {"status": "모름"},
        {"status": None, "place_pending": True}, {"status": None, "dispatch_pending": True},
        {"status": None, "relation_filter": True}, {"status": None, "find": "N-1"},
        {"status": None, "find": "없는말"}, {"status": None, "mine_user_id": 1},
    ]
    calls = [dict(one, page=page) for one in filters for page in (1, 2)] + [{"status": None, "page": 99}]

    def run(function: Callable) -> Callable:
        return lambda session: [json.dumps(function(session, **call), ensure_ascii=False,
                                           default=lambda value: getattr(value, "id", None) or str(value))
                                for call in calls]

    old, new = pair("naver_ingest:_link_rows")
    answers = twin.same((run(old), run(new)), DB).result
    rows = [row for answer in answers for row in json.loads(answer)[0]]
    assert len(json.loads(answers[0])[0]) == 6 and len(json.loads(answers[1])[0]) == 6
    assert {"linked", "collected", "failed", "review"} <= {row["foms_state"] for row in rows}


def _link(pick: random.Random, number: int) -> SimpleNamespace:
    return SimpleNamespace(raw_snapshot=None if pick.random() < 0.05 else _raw(pick, f"N-{number}", f"P-{number}"),
                           relation=pick.choice([None, "", " addon ", "REPAY", "NEW"]),
                           triage_state=pick.choice(TRIAGE))


def test_연결_줄_하나에서_뽑는_상태_값이_같다():
    pick = random.Random(7)
    seen_done: set[tuple[str, bool]] = set()
    for number in range(120):
        link = _link(pick, number)
        axes = same_answer("naver_ingest:_history_member_axes", link, summarize_snapshot(link.raw_snapshot)).result
        seen_done.add((axes["claim_kind"], bool(axes["claim_done_at"])))
    assert {("CANCEL", True), ("CANCEL", False), ("RETURN", True), ("RETURN", False)} <= seen_done


def test_취소한_줄에_남은_반품_기록은_쓰지_않는다():
    """취소에는 수거가 없다. 원본에 반품 덩이가 남아 있어도 그 값이 취소 줄에 새면 안 된다."""
    raw = samples.snapshot("CANCEL_REQUEST", "N-1", "P-1")
    raw["return"] = {"collectCompletedDate": "2026-09-10T09:00:00.0+09:00",
                     "refundExpectedDate": "2026-09-20T09:00:00.0+09:00"}
    link = SimpleNamespace(raw_snapshot=raw, relation="NEW", triage_state=None)
    axes = same_answer("naver_ingest:_history_member_axes", link, summarize_snapshot(raw)).result
    assert (axes["claim_collect_done_at"], axes["claim_refund_expected_at"]) == ("", "")


def _member(pick: random.Random, number: int) -> dict[str, Any]:
    """집 한 줄의 재료가 되는 연결 줄 값."""
    link = _link(pick, number)
    summary = summarize_snapshot(link.raw_snapshot)
    order_id = pick.choice([None, 11, 12])
    order = pick.choice([None, SimpleNamespace(status="RECEIVED", deleted_at=None),
                         SimpleNamespace(status="deleted", deleted_at=None),
                         SimpleNamespace(status=None, deleted_at="2026-09-05 10:00:00")])
    new_axes = pair("naver_ingest:_history_member_axes")[1]
    return {"order_id": order_id, "_order": order, "claim_label": summary["claim_label"],
            "place_confirmed": pick.random() < 0.6, **new_axes(link, summary)}


def test_집의_상태_칸이_같다():
    pick = random.Random(11)
    hidden: set[bool] = set()
    for number in range(150):
        group = [_member(pick, number * 10 + item) for item in range(pick.randint(1, 4))]
        lead = pick.choice(group)
        ordered = [lead, *[row for row in group if row is not lead]]
        statuses = pick.sample(["LINKED", "COLLECTED", "FAILED", "PENDING_REVIEW"], pick.choice([1, 1, 1, 2]))
        axes = same_answer("naver_ingest:_history_group_axes", group, lead=lead, ordered=ordered,
                           statuses=statuses).result
        hidden.add(axes["foms_badge_hidden"])
    assert hidden == {True, False}
