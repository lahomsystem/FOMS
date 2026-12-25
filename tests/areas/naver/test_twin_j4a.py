"""한꺼번에 발송할 집을 고르는 답이 옛 코드와 같은지 견준다.

보내지 말아야 할 집이 발송되면 되돌릴 수 없으므로, 갈래마다 집을 하나씩 심고 새 코드가 낸 상태와 까닭도 함께 확인한다.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

import pytest
from sqlalchemy.exc import OperationalError

from db import db_session
from foms.areas.naver.service import dispatch_preview
from foms.areas.naver.service.backfill import SETTING_KEY as BACKFILL_KEY
from models import ExternalOrderLink, Order, OrderScheduleDate, SystemSetting
from tests.areas.naver.samples import runner
from tests.areas.naver.shop import days_ago
from tests.support.naver_twin import DB, Twin

DAY = "2026-09-15"
OLD = "bulk_dispatch:"
SENT = {"dispatched_at": "2026-09-14T01:30:00"}
SENT_LATER = {"dispatched_at": "2026-09-15T02:40:00"}
FAILED = {"last_error": "네이버가 답하지 않음", "last_error_action": "dispatch"}
CONFIRM_FAILED = {"last_error": "발주확인 거절", "last_error_action": "confirm"}
CANCEL_FAILED = {"last_error": "취소 거절", "last_error_action": "cancel"}
PARTIAL = {"canceled_at": "2026-09-14T01:00:00", "cancel_scope": "partial"}
WHOLE = {"canceled_at": "2026-09-14T01:00:00", "cancel_scope": "household"}
CLAIMED = "취소·반품·교환이 걸린 주문입니다 — 판매자센터에서 처리하세요."
ONLY_CANCELED = "취소한 상품주문만 남았습니다 — 보낼 상품주문이 없습니다."


def _order(customer: str = "홍길동", *, orderer: Any = "라홈", received: str = DAY, measured: str | None = DAY,
           done: bool = False, phone: str = "01000000000") -> int:
    order = Order(received_date=received, customer_name=customer, phone=phone, erp_phone_digits=phone,
                  address="서울시 강남구 테헤란로 152", product="붙박이장", status="MEASURE", is_erp_order=True,
                  measurement_completed=done, created_at=days_ago(1),
                  structured_data={"parties": {"orderer": {"name": orderer}}})
    db_session.add(order)
    db_session.flush()
    if measured:
        db_session.add(OrderScheduleDate(order_id=order.id, kind="measurement", date=measured, source="beta_schedule"))
        db_session.flush()
    return order.id


def _link(order_no: str, item: int, order_id: int | None, state: dict[str, Any] | None = None, *, claim: str = "",
          sent: str = "", place: str | None = "OK", sync: str = "LINKED", phone: str = "01011112222",
          name: str = "박보기", status: str = "PAYED", channel: str = "NAVER",
          relation: str | None = None) -> int:
    product: dict[str, Any] = {
        "productOrderId": f"{order_no}-{item}", "productOrderStatus": status,
        "shippingAddress": {"name": name, "tel1": phone, "baseAddress": "서울시 강남구 테헤란로 152"}}
    if claim:
        product.update(claimStatus=claim, claimType=claim.split("_")[0])
    raw: dict[str, Any] = {"order": {"orderId": order_no, "ordererTel": phone}, "productOrder": product}
    if sent:
        raw["delivery"] = {"sendDate": sent}
    row = ExternalOrderLink(
        channel=channel, external_id=f"{order_no}-{item}", external_order_no=order_no, sync_status=sync,
        place_order_status=place, raw_snapshot=raw, order_id=order_id, created_at=days_ago(1), relation=relation,
        triage_state={"fulfillment": state} if state else None)
    db_session.add(row)
    db_session.flush()
    return row.id


#: 집 이름 -> (상품주문마다 넣을 값, 새 코드가 내야 할 상태, 보낼 수 있는지, 까닭)
HOUSES: dict[str, tuple[list[dict[str, Any]], str, bool, str]] = {
    "그대로 보냄": ([{}, {}], "pending", True, ""),
    "일부 나감": ([{"state": SENT}, {}], "pending", True, ""),
    "다 나감": ([{"state": SENT}, {"state": SENT_LATER}], "sent", False, ""),
    "판매자센터에서 나감": ([{"sent": "2026-09-14T10:00:00+09:00"}] * 2, "sent", False, ""),
    "나눠 나감": ([{"sent": "2026-09-14T10:00:00+09:00"}, {"state": SENT}], "sent", False, ""),
    "나갔는데 옛 실패가 남음": ([{"state": FAILED, "sent": "2026-09-14T10:00:00+09:00"}], "sent", False, ""),
    "실패함": ([{}, {"state": FAILED}], "failed", True, ""),
    "발주확인만 실패함": ([{"state": CONFIRM_FAILED}], "pending", True, ""),
    "발주확인 전": ([{"place": None}, {}], "blocked", False, "발주확인이 먼저입니다(발주확인 전 상품주문 1건)."),
    "발주확인 전이고 실패함": ([{"place": None, "state": FAILED}], "blocked", False,
                      "발주확인이 먼저입니다(발주확인 전 상품주문 1건)."),
    "수집이 덜 됨": ([{"sync": "FAILED"}], "blocked", False,
                "수집이 완전하지 않습니다(상태 이상 1건) — 다시 읽은 뒤 처리하세요."),
    "집 전체 취소": ([{"state": WHOLE}, {}], "blocked", False, "취소한 주문입니다(취소된 상품주문 1건)."),
    "취소 실패": ([{"state": CANCEL_FAILED}, {}], "blocked", False,
              "취소가 실패한 상품주문이 있습니다(1건) — 취소를 먼저 끝내세요."),
    "모두 클레임": ([{"claim": "CANCEL_REQUEST"}, {"claim": "RETURN_REQUEST"}], "blocked", False, CLAIMED),
    "모두 취소 확정": ([{"claim": "CANCEL_DONE"}] * 2, "blocked", False, CLAIMED),
    "일부 클레임": ([{"claim": "CANCEL_REQUEST"}, {}], "pending", True, ""),
    "일부 부분 취소": ([{"state": PARTIAL}, {}], "pending", True, ""),
    "부분 취소만 남음": ([{"state": PARTIAL}], "blocked", False, ONLY_CANCELED),
    "나가고 부분 취소만 남음": ([{"state": SENT}, {"state": PARTIAL}], "blocked", False, ONLY_CANCELED),
    "나가고 클레임만 남음": ([{"state": SENT}, {"claim": "CANCEL_DONE"}], "sent", False, ""),
    "나가고 클레임과 부분 취소가 남음": ([{"state": SENT}, {"claim": "CANCEL_DONE"}, {"state": PARTIAL}],
                            "sent", False, ""),
    "나갔지만 집이 취소로 잠김": ([{"state": {**SENT, **WHOLE}}, {"claim": "CANCEL_DONE"}], "sent", False,
                        "취소한 주문입니다(취소된 상품주문 1건)."),
    "나가고 클레임이 있어도 보낼 것이 남음": ([{"state": SENT}, {"claim": "CANCEL_DONE"}, {}], "pending", True, ""),
    "클레임 걸린 것의 발주확인과 수집은 안 봄": ([{"claim": "CANCEL_REQUEST", "place": None, "sync": "FAILED"}, {}],
                                "pending", True, ""),
    "부분 취소한 것의 발주확인과 수집은 안 봄": ([{"state": PARTIAL, "place": None, "sync": "FAILED"}, {}],
                                "pending", True, ""),
    "모두 클레임이고 취소도 실패함": ([{"claim": "CANCEL_REQUEST", "state": CANCEL_FAILED}], "blocked", False, CLAIMED),
    "부분 취소만 남고 취소도 실패함": ([{"state": {**PARTIAL, **CANCEL_FAILED}}], "blocked", False,
                          "취소가 실패한 상품주문이 있습니다(1건) — 취소를 먼저 끝내세요."),
    "취소 실패 글이 빈칸뿐": ([{"state": {**CANCEL_FAILED, "last_error": "  "}}], "pending", True, ""),
    "모두 추가결제": ([{"relation": "ADDON", "place": None}] * 2, "pending", True, ""),
    "추가결제와 새 주문이 섞임": ([{"relation": "ADDON", "place": None}, {"relation": "NEW"}], "blocked", False,
                       "발주확인이 먼저입니다(발주확인 전 상품주문 1건)."),
    "우리가 발주확인함": ([{"state": {"place_confirmed_at": "2026-09-14T01:00:00"}, "place": None}], "pending", True, ""),
}


def _plant_houses() -> None:
    for number, (items, *_told) in enumerate(HOUSES.values(), 1):
        order_id = _order(f"보기{number}", done=number % 2 == 0)
        for item, options in enumerate(items, 1):
            _link(f"N-{number:02}", item, order_id, **options)


def _plant_corners() -> None:
    """집을 묶거나 그날 것을 고를 때 갈리는 자료."""
    order_id = _order("여럿", done=True)
    other = _order("여럿 둘째", done=False)
    _link("M-1", 2, order_id)
    _link("M-1", 1, other)
    _link("M-1", 3, None, sync="COLLECTED")                      # 같은 집인데 주문이 없는 것
    _link("M-1", 4, None, phone="01099990000")                   # 주문번호만 같은 남의 집
    _link("M-2", 1, _order("다른 날", measured="2026-09-16"))
    _link("M-3", 1, _order("다른 채널"), channel="OTHER")
    mixed = _order("모은 집")                                       # 그날 것은 다 막혔고 다른 날 것은 멀쩡하다
    _link("M-4", 1, mixed, claim="CANCEL_REQUEST")
    _link("M-4", 2, _order("모은 집 다른 날", measured=None))
    mixed = _order("모은 집 둘")
    _link("M-5", 1, mixed, PARTIAL)
    _link("M-5", 2, _order("모은 집 둘 다른 날", measured=None), SENT)
    both = _order("클레임과 부분 취소")
    _link("M-6", 1, both, PARTIAL)
    _link("M-6", 2, both, claim="CANCEL_REQUEST")
    _link("M-6", 3, _order("또 다른 날", measured=None))
    _link("M-7", 1, _order(""), {**SENT, "dispatched_at": "읽을 수 없는 때"})


def _plant_repaid() -> None:
    """취소하고 다시 결제한 집. 옛 집은 다시 결제한 집으로 나간 것으로 본다."""
    order_id = _order("다시 결제")
    _link("R-1", 1, order_id, claim="CANCEL_DONE")
    _link("R-2", 1, order_id, SENT)
    _link("R-3", 1, order_id, SENT_LATER)
    _link("R-4", 1, order_id, claim="CANCEL_REQUEST")             # 확정 전이라 그대로 막힌다
    _link("R-5", 1, _order("다시 결제 안 함"), claim="CANCEL_DONE")
    same_time = _order("같은 때 나감")
    _link("R-6", 1, same_time, claim="RETURN_DONE")
    _link("R-7", 1, same_time, SENT)
    _link("R-8", 1, same_time, SENT)


def _summary(name: str) -> tuple[Callable, Callable]:
    return runner(OLD + name, [lambda run, session, day=day: run(session, on_date=day)
                               for day in (DAY, "2026-09-16", "2026-01-01")])


def test_막는_까닭마다_집의_상태가_같다(twin: Twin) -> None:
    _plant_houses()

    seen = twin.same(_summary("build_day_summary"), DB)

    told = {name: (target.state, target.eligible, target.reason)
            for name, target in zip(HOUSES, seen.result[0], strict=True)}
    assert told == {name: tuple(house[1:]) for name, house in HOUSES.items()}
    assert seen.result[2] == []


@pytest.mark.parametrize("plant", [_plant_corners, _plant_repaid])
@pytest.mark.parametrize("name", ["build_day_summary", "select_targets"])
def test_집을_묶고_고르는_답이_같다(twin: Twin, name: str, plant: Callable[[], None]) -> None:
    plant()

    seen = twin.same(_summary(name), DB)

    assert seen.result[0]


def test_여러_갈래의_집이_바라던_답을_낸다(twin: Twin) -> None:
    _plant_corners()
    _plant_repaid()

    targets = {target.external_order_no: target
               for target in twin.same(_summary("build_day_summary"), DB).result[0]}

    assert "M-2" not in targets and "M-3" not in targets
    assert len(targets["M-1"].link_ids) == 3 and len(targets["M-1"].pending_link_ids) == 2
    assert targets["M-1"].measurement_done is False
    assert (targets["M-4"].state, targets["M-4"].reason) == ("blocked", CLAIMED)
    assert (targets["M-5"].state, targets["M-5"].reason) == ("blocked", ONLY_CANCELED)
    assert (targets["M-6"].state, targets["M-6"].reason) == ("blocked", CLAIMED)
    assert (targets["R-1"].state, targets["R-1"].superseded_by) == ("superseded", "R-3")
    assert [targets[no].state for no in ("R-4", "R-5")] == ["blocked", "blocked"]


def test_보낼_집을_상한까지_고르는_답이_같다(twin: Twin) -> None:
    _plant_houses()
    good = sum(1 for house in HOUSES.values() if house[2])

    seen = twin.same(runner(OLD + "select_sendable", [
        lambda run, session, limit=limit: run(session, on_date=DAY, limit=limit)
        for limit in (None, 0, 1, good - 1, good, good + 1)]), DB)

    assert [(len(chosen), total) for chosen, total in seen.result] == [
        (count, good) for count in (good, 0, 1, good - 1, good, good)]
    assert all(target.eligible for chosen, _total in seen.result for target in chosen)


# ── 여기서는 보낼 수 없는 주문 ──────────────────────────────────────────────


def _plant_unlinked(start: Any) -> dict[str, int]:
    """네이버 연결이 없는 주문들. 접수일은 수집 시작(2026-08-01)에서 14일이 지난 날 앞뒤로 둔다."""
    if start is not None:
        db_session.add(SystemSetting(setting_key=BACKFILL_KEY, setting_value={"requested_from": start}))
    planted = {
        "경계 전날": _order("가", received="2026-08-14"),
        "경계 날": _order("나", received="2026-08-15"),
        "뒤": _order("", received="2026-09-10"),
        "접수일 없음": _order("다", received=""),
        "다른 발주사": _order("라", orderer="다른가구"),
        "발주사 없음": _order("마", orderer=None),
        "짚은 주문": _order("바"),
        "끝난 집": _order("사"),
        "연결 있음": _order("아"),
        "다른 채널": _order("자"),
        "다른 날": _order("차", measured="2026-09-16"),
    }
    _link("U-1", 1, planted["연결 있음"])
    _link("U-2", 1, planted["다른 채널"], channel="OTHER")
    db_session.flush()
    return planted


@pytest.mark.parametrize(("start", "known"), [
    ("2026-08-01T00:00:00+09:00", True), ("2026-08-01", True), (None, False), ("", False), ("날짜가 아님", False)])
def test_보낼_수_없는_주문을_같게_가른다(twin: Twin, start: Any, known: bool) -> None:
    planted = _plant_unlinked(start)
    matched, closed = {planted["짚은 주문"]}, {planted["끝난 집"]}
    everyone = set(planted.values())

    seen = twin.same(runner(OLD + "classify_unsendable", [
        lambda run, session: run(session, on_date=DAY, matched_order_ids=matched, closed_order_ids=closed),
        lambda run, session: run(session, on_date=DAY),
        lambda run, session: run(session, on_date=DAY, matched_order_ids=everyone),
        lambda run, session: run(session, on_date=DAY, matched_order_ids=everyone - {planted["연결 있음"]}),
        lambda run, session: run(session, on_date="2026-01-01"),
    ]), DB)

    names = {number: name for name, number in planted.items()}
    first = {side: {names[row["order_id"]] for row in seen.result[0][side]} for side in ("foreign", "unknown")}
    surely = {"경계 날", "뒤", "다른 채널"}
    unsure = {"경계 전날", "접수일 없음", "끝난 집"}
    assert first == ({"foreign": surely, "unknown": unsure} if known else
                     {"foreign": set(), "unknown": surely | unsure})
    assert all(answer["foreign"] == answer["unknown"] == [] for answer in seen.result[2:])


# ── 미리 보기 ───────────────────────────────────────────────────────────────


def _plant_all() -> None:
    _plant_houses()
    _plant_repaid()
    _plant_unlinked("2026-08-01")
    _plant_loose()


def _plant_loose() -> None:
    """붙이면 대상이 될 집 하나와, 취소가 확정됐거나 이미 끝나 빼야 할 집."""
    for number, options in enumerate(({}, {"claim": "CANCEL_DONE"}, {"status": "PURCHASE_DECIDED"}), 1):
        phone = f"0102222000{number}"
        _order(f"안 붙음{number}", phone=phone, orderer="라홈")
        _link(f"L-{number}", 1, None, sync="COLLECTED", phone=phone, **options)


def _plant_sent() -> None:
    _link("S-1", 1, _order(), SENT)
    _link("S-2", 1, _order(), SENT_LATER)


def _plant_partly() -> None:
    _plant_sent()
    _link("S-3", 1, _order())


def _plant_superseded_partly() -> None:
    """나간 집은 다른 날 것이라 남은 집과 다시 결제한 집만 보인다."""
    _plant_repaid()
    _link("S-4", 1, _order(), FAILED)


def _plant_unread_time() -> None:
    _link("S-5", 1, _order(), {"dispatched_at": "읽을 수 없는 때"})


def _plant_only_claim_excluded() -> None:
    _order("안 붙음", phone="01022220009")
    _link("L-9", 1, None, sync="COLLECTED", phone="01022220009", claim="CANCEL_DONE")


def _plant_only_closed() -> None:
    _order("안 붙음", phone="01022220008")
    _link("L-8", 1, None, sync="COLLECTED", phone="01022220008", status="PURCHASE_DECIDED")


@pytest.mark.parametrize(("plant", "state", "show"), [
    (lambda: None, "none", False),
    (lambda: _plant_unlinked("2026-08-01"), "pending", True),
    (_plant_all, "partial", True),
    (_plant_loose, "none", True),
    (_plant_only_claim_excluded, "none", True),
    (_plant_only_closed, "none", True),
    (lambda: _order(received="2026-09-10"), "none", False),
    (_plant_sent, "done", True),
    (_plant_partly, "partial", True),
    (_plant_superseded_partly, "partial", True),
    (_plant_unread_time, "done", True),
    (lambda: _link("S-6", 1, _order()), "pending", True),
], ids=["빈 날", "연결 없는 주문", "모두", "붙일 집", "취소 확정만", "끝난 집만", "못 보내는 주문만", "다 나감",
        "일부 나감", "다시 결제", "때를 못 읽음", "안 나감"])
def test_미리_보기가_같다(twin: Twin, plant: Callable[[], Any], state: str, show: bool) -> None:
    plant()

    seen = twin.same(OLD + "build_preview", DB, on_date=DAY)

    assert (seen.result["state"], seen.result["show"]) == (state, show)


def test_미리_보기가_집을_바르게_센다(twin: Twin) -> None:
    _plant_all()

    told = twin.same(OLD + "build_preview", DB, on_date=DAY).result

    assert told["count"] == told["eligible"] + told["blocked"] == len(told["rows"])
    assert told["day_total"] == told["count"] + told["sent"] + told["superseded"]
    assert (told["superseded"], told["failed"], told["last_sent_time"]) == (2, 1, "11:40")
    assert (told["unlinked"], told["unlinked_excluded"], told["unlinked_excluded_closed"]) == (1, 1, 1)
    assert "안 붙음3" in {row["customer"] for row in told["unknown"]}
    assert "안 붙음1" not in {row["customer"] for row in told["foreign"] + told["unknown"]}


@pytest.mark.parametrize("broken", ["build_day_summary", "find_unlinked_matches", "classify_unsendable"])
def test_읽지_못하면_빈_미리_보기를_같게_준다(twin: Twin, broken: str) -> None:
    _plant_sent()

    def fail(*_args: Any, **_kwargs: Any) -> None:
        raise OperationalError("SELECT 1", {}, Exception("끊김"))

    twin.swap(OLD + broken, fail)

    told = twin.same(OLD + "build_preview", DB, on_date=DAY).result

    assert (told["show"], told["state"], told["day_total"]) == (False, "none", 0)


@pytest.mark.parametrize("settings", [
    {}, {"FOMS_NAVER_AUTO_DISPATCH_ENABLED": "1"},
    {"FOMS_NAVER_AUTO_DISPATCH_ENABLED": "1", "FOMS_NAVER_AUTO_DISPATCH_AT": "17:05"},
    {"FOMS_NAVER_AUTO_DISPATCH_ENABLED": "0", "FOMS_NAVER_AUTO_DISPATCH_AT": ""}])
def test_저절로_발송_안내가_같다(twin: Twin, monkeypatch: pytest.MonkeyPatch, settings: dict[str, str]) -> None:
    for name in ("FOMS_NAVER_AUTO_DISPATCH_ENABLED", "FOMS_NAVER_AUTO_DISPATCH_AT"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("FOMS_NAVER_BULK_DISPATCH_ENABLED", "1")
    for name, value in settings.items():
        monkeypatch.setenv(name, value)

    told = twin.same(OLD + "auto_dispatch_notice").result

    assert told["at"] == (settings.get("FOMS_NAVER_AUTO_DISPATCH_AT") or "16:50")
    assert told["enabled"] is (settings.get("FOMS_NAVER_AUTO_DISPATCH_ENABLED") == "1")


def test_기록에_남는_글이_같다(twin: Twin, caplog: pytest.LogCaptureFixture) -> None:
    _plant_all()
    db_session.get(SystemSetting, BACKFILL_KEY).setting_value = {"requested_from": "날짜가 아님"}

    with caplog.at_level(logging.INFO, logger=dispatch_preview.logger.name):
        twin.same(OLD + "build_preview", DB, on_date=DAY)
        _chosen, total = twin.same(OLD + "select_sendable", DB, on_date=DAY, limit=1).result
        twin.same(OLD + "select_sendable", DB, on_date=DAY, limit=total)         # 딱 상한이면 잘렸다고 적지 않는다

    lines = [(record.filename == "bulk_dispatch.py", record.name, record.levelname, record.getMessage())
             for record in caplog.records]
    old, new = ([line[1:] for line in lines if line[0] is side] for side in (True, False))
    assert old == new
    assert len(old) >= 6
