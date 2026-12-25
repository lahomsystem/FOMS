"""저절로 발송하기와 짝 없는 네이버 주문 찾기가 옛 코드와 같은지 견준다.

저절로 발송은 사람 없이 돈다. 두 번 나가거나 아예 안 나가는 일이 없는지, 답뿐 아니라 대기열과 적은 기록까지 함께 확인한다.
"""

from __future__ import annotations

import datetime as dt
import logging
from collections.abc import Callable
from typing import Any

import pytest

from db import db_session
from foms.areas.naver.service import auto_dispatch, dispatch_preview, unlinked_matches
from foms.areas.naver.service.auto_dispatch_state import SETTING_KEY
from foms.services.integrations.naver_commerce import bulk_dispatch as old_bulk
from models import ExternalOrderLink, Notification, Order, OrderScheduleDate, SecurityLog, SystemSetting, User
from tests.areas.naver.samples import runner
from tests.areas.naver.shop import days_ago
from tests.support.naver_twin import DB, Twin

DAY = "2026-09-15"
NOW = dt.datetime(2026, 9, 15, 16, 50, tzinfo=dt.timezone(dt.timedelta(hours=9)))
HOLIDAY = "2026-09-13"
RUN = "auto_dispatch:run_auto_dispatch"
FIND = "bulk_dispatch:find_unlinked_matches"
ENQUEUE = "foms.services.jobs.queue:enqueue_naver_fulfillment"
PHONE, OTHER_PHONE, NO_PHONE = "01022220001", "01022220002", "01099990000"


def _order(customer: str | None = "홍길동", phone: str = "", *, digits: str | None = None) -> int:
    order = Order(received_date=DAY, customer_name=customer, phone=phone, erp_phone_digits=digits,
                  address="서울시 강남구 테헤란로 152", product="붙박이장", status="MEASURE", is_erp_order=True,
                  measurement_completed=False, created_at=days_ago(1), structured_data={})
    db_session.add(order)
    db_session.flush()
    db_session.add(OrderScheduleDate(order_id=order.id, kind="measurement", date=DAY, source="beta_schedule"))
    db_session.flush()
    return order.id


def _link(order_no: str | None, item: int, order_id: int | None = None, *, name: str = "김철수",
          phone: str = NO_PHONE, orderer_phone: str = NO_PHONE, status: str = "PAYED", claim: str = "",
          place: str | None = "OK", copied: bool = True, days: float = 1, channel: str = "NAVER") -> int:
    """연결 줄 하나. ``copied`` 가 거짓이면 전화와 이름을 따로 옮겨 적지 않은 옛 줄이다."""
    external_id = f"{order_no}-{item}"
    product: dict[str, Any] = {"productOrderId": external_id, "productOrderStatus": status,
                               "shippingAddress": {"name": name, "tel1": phone}}
    if claim:
        product.update(claimStatus=claim, claimType=claim.split("_")[0])
    row = ExternalOrderLink(
        channel=channel, external_id=external_id, external_order_no=order_no, order_id=order_id,
        sync_status="LINKED" if order_id else "COLLECTED", place_order_status=place, created_at=days_ago(days),
        raw_snapshot={"order": {"orderId": order_no, "ordererTel": orderer_phone}, "productOrder": product})
    if copied:
        row.recipient_name, row.recipient_phone_digits, row.orderer_phone_digits = name, phone, orderer_phone
    db_session.add(row)
    db_session.flush()
    return row.id


# ---- 저절로 발송하기 ----

@pytest.fixture(autouse=True)
def _switches_on(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FOMS_NAVER_BULK_DISPATCH_ENABLED", "1")
    monkeypatch.setenv("FOMS_NAVER_AUTO_DISPATCH_ENABLED", "1")


def _houses(ready: int = 2, blocked: int = 1) -> list[int]:
    """보낼 집과 막힌 집을 심고, 보낼 집의 연결 줄 id 를 돌려준다."""
    for index in range(blocked):
        _link(f"B-{index}", 1, _order(), place=None)
    return [_link(f"R-{index}", 1, _order()) for index in range(ready)]


def _remember(**state: Any) -> None:
    db_session.add(SystemSetting(setting_key=SETTING_KEY, setting_value=state, version=4))
    db_session.flush()


def _state() -> dict[str, Any]:
    db_session.expire_all()
    row = db_session.get(SystemSetting, SETTING_KEY)
    return row.setting_value if row else {}


def _sent_ids(seen: Any) -> list[int]:
    """대기열에 넣은 발송 일의 연결 줄 id."""
    return [args[0] for name, args, _options in seen.queue if name.endswith("run_naver_fulfillment_task")]


@pytest.mark.parametrize("off", ["FOMS_NAVER_BULK_DISPATCH_ENABLED", "FOMS_NAVER_AUTO_DISPATCH_ENABLED"])
@pytest.mark.parametrize("force", [False, True])
def test_스위치가_꺼지면_아무것도_하지_않는다(twin: Twin, monkeypatch: pytest.MonkeyPatch, off: str, force: bool) -> None:
    monkeypatch.setenv(off, "0")
    _houses()

    seen = twin.same(RUN, DB, now=NOW, force=force)

    assert seen.result["outcome"] == "disabled"
    assert not seen.queue and not seen.db


def test_쉬는_날에는_보내지_않고_본_것만_적는다(twin: Twin) -> None:
    _houses()

    seen = twin.same(RUN, DB, now=NOW, on_date=HOLIDAY)

    assert seen.result["outcome"] == "holiday" and not seen.queue
    assert _state() == {"last_outcome": "holiday", "last_checked_at": NOW.isoformat(), "rev": 1}
    assert "commit" in seen.order[:seen.order.index("함수 끝")]


@pytest.mark.parametrize(("last", "outcome"), [(DAY, "already_ran"), ("2026-09-14", "sent"), (None, "sent")])
def test_하루에_한_번만_보낸다(twin: Twin, last: str | None, outcome: str) -> None:
    ready = _houses()
    _remember(last_run_date=last, rev=7)

    seen = twin.same(RUN, DB, now=NOW)

    assert seen.result["outcome"] == outcome
    assert _sent_ids(seen) == (ready if outcome == "sent" else [])
    assert _state()["rev"] == (8 if outcome == "sent" else 7)


@pytest.mark.parametrize("day", [DAY, HOLIDAY])
def test_사람이_시키면_이미_돌았거나_쉬는_날이어도_보낸다(twin: Twin, day: str) -> None:
    ready = _houses()
    for row in db_session.query(OrderScheduleDate):
        row.date = day
    _remember(last_run_date=day)

    seen = twin.same(RUN, DB, now=NOW, on_date=day, force=True)

    assert seen.result["outcome"] == "sent" and _sent_ids(seen) == ready


@pytest.mark.parametrize("blocked", [0, 2])
def test_보낼_집이_없으면_오늘은_끝난_것으로_적는다(twin: Twin, blocked: int) -> None:
    _houses(ready=0, blocked=blocked)

    seen = twin.same(RUN, DB, now=NOW)

    assert (seen.result["outcome"], seen.result["blocked"]) == ("no_target", blocked)
    assert not seen.queue and not db_session.query(Notification).count()
    assert (_state()["last_run_date"], _state()["last_summary"]["blocked"]) == (DAY, blocked)
    assert "commit" in seen.order[:seen.order.index("함수 끝")]


def test_이미_다_보낸_집은_막힌_집으로_세지_않는다(twin: Twin) -> None:
    ready = _houses(ready=1, blocked=1)
    done = db_session.get(ExternalOrderLink, _link("S-1", 1, _order()))
    done.triage_state = {"fulfillment": {"dispatched_at": NOW.isoformat()}}
    db_session.flush()

    seen = twin.same(RUN, DB, now=NOW)

    assert (_sent_ids(seen), seen.result["blocked"]) == (ready, 1)


@pytest.mark.parametrize(("ready", "blocked", "limit"), [(2, 1, 50), (1, 0, 50), (3, 2, 2), (2, 0, 2)],
                         ids=["일부 막힘", "모두 보냄", "넘쳐서 잘림", "딱 맞음"])
def test_보낸_집과_알림과_기록이_같다(twin: Twin, monkeypatch: pytest.MonkeyPatch, ready: int, blocked: int,
                         limit: int) -> None:
    db_session.add_all([User(username=f"admin{index}", name="이영희", password="x", role="ADMIN", is_active=True)
                        for index in range(2)])
    links = _houses(ready, blocked)
    for module in (old_bulk, auto_dispatch, dispatch_preview):
        monkeypatch.setattr(module, "BULK_DISPATCH_LIMIT", limit)

    seen = twin.same(RUN, DB, now=NOW)

    sent = links[:limit]
    assert _sent_ids(seen) == sent
    assert seen.result == {"outcome": "sent", "date": DAY, "queued": len(sent), "blocked": blocked, "total": ready,
                           "truncated": ready > limit, "failed": 0}
    [note] = db_session.query(Notification).all()
    assert ("막힌 집" in note.message, "일부만" in note.message) == (blocked > 0, ready > limit)
    assert db_session.query(SecurityLog).one().detail["link_ids"] == sent
    assert _state()["last_run_date"] == DAY
    assert "commit" in seen.order[:seen.order.index("함수 끝")]


def test_일부만_대기열에_들어가면_들어간_집만_센다(twin: Twin) -> None:
    first, second, third = _houses(ready=3)
    twin.watch(ENQUEUE, lambda link_id, *_rest: link_id != second)

    seen = twin.same(RUN, DB, now=NOW)

    assert (seen.result["outcome"], seen.result["queued"], seen.result["failed"]) == ("sent", 2, 1)
    log = db_session.query(SecurityLog).one()
    assert log.detail["link_ids"] == [first, third] and "큐 실패 1집" in log.message
    assert len(seen.queue) == 3


@pytest.mark.parametrize("before", [None, {"last_run_date": "2026-09-14", "last_run_at": "어제", "rev": 3}])
def test_한_집도_못_넣으면_오늘_다시_보내게_둔다(twin: Twin, before: dict[str, Any] | None) -> None:
    ready = _houses()
    if before:
        _remember(**before)
    twin.queue_on = False

    seen = twin.same(RUN, DB, now=NOW)

    assert (seen.result["outcome"], seen.result["failed"]) == ("queue_failed", len(ready))
    assert "last_run_date" not in _state() and _state()["last_outcome"] == "queue_failed"
    assert not db_session.query(Notification).count() and not db_session.query(SecurityLog).count()
    assert "commit" in seen.order[:seen.order.index("함수 끝")]

    twin.queue_on = True
    assert _sent_ids(twin.same(RUN, DB, now=NOW)) == ready


def test_넣은_뒤_알림에서_오류가_나면_기록하지_않는다(twin: Twin) -> None:
    _houses()

    def fail(*_args: Any) -> None:
        raise RuntimeError("알림을 만들지 못함")

    twin.swap("foms.services.notifications.recipients:fan_out_new_notification", fail)

    seen = twin.same(RUN, DB, now=NOW, error="RuntimeError")

    assert seen.order.count("commit") == seen.order[seen.order.index("함수 끝"):].count("commit")


@pytest.mark.parametrize("saved", ["글자", ["목록"], None])
def test_적어_둔_기록이_깨졌어도_보낸다(twin: Twin, saved: Any) -> None:
    ready = _houses()
    db_session.add(SystemSetting(setting_key=SETTING_KEY, setting_value=saved))
    db_session.flush()

    assert _sent_ids(twin.same(RUN, DB, now=NOW)) == ready


def test_날짜를_안_주면_지금_날짜로_보낸다(twin: Twin) -> None:
    ready = _houses()

    seen = twin.same(RUN, DB)

    assert seen.result["date"] == DAY and _sent_ids(seen) == ready


# ---- 짝 없는 네이버 주문 찾기 ----

def _found(seen: Any) -> list[tuple[str, int, int, str]]:
    return [(row["order_no"], row["order_id"], row["links"], row["reason"]) for row in seen.result]


@pytest.mark.parametrize("copied", [True, False], ids=["옮겨 적은 줄", "옛 줄"])
@pytest.mark.parametrize(("link", "reason"), [
    ({"phone": PHONE}, "전화 일치"), ({"orderer_phone": PHONE}, "전화 일치"), ({"name": "홍길동"}, "수령인명 일치"),
    ({"name": "이영희"}, ""), ({"phone": PHONE, "channel": "OTHER"}, ""),
    ({"phone": PHONE, "days": 59.9}, "전화 일치"), ({"phone": PHONE, "days": 60}, "전화 일치"),
    ({"phone": PHONE, "days": 60.1}, ""),
], ids=["받는 사람 전화", "주문한 사람 전화", "받는 사람 이름", "안 맞음", "다른 곳 주문", "60일 안", "딱 60일", "60일 지남"])
def test_전화와_이름으로_찾는다(twin: Twin, link: dict[str, Any], reason: str, copied: bool) -> None:
    order_id = _order("홍길동", "010-2222-0001")
    _link("A-1", 1, copied=copied, **link)

    seen = twin.same(FIND, DB, on_date=DAY)

    assert _found(seen) == ([("A-1", order_id, 1, reason)] if reason else [])


def test_옮겨_적은_전화로도_찾는다(twin: Twin) -> None:
    order_id = _order("홍길동", "", digits=OTHER_PHONE)
    _link("A-1", 1, phone=OTHER_PHONE)

    assert _found(twin.same(FIND, DB, on_date=DAY)) == [("A-1", order_id, 1, "전화 일치")]


@pytest.mark.parametrize("phone_first", [True, False])
def test_한_집에서_갈리면_전화로_맞은_주문이다(twin: Twin, phone_first: bool) -> None:
    by_phone, _by_name = _order("이영희", PHONE), _order("홍길동", OTHER_PHONE)
    links = [{"phone": PHONE}, {"name": "홍길동"}]
    for item, link in enumerate(links if phone_first else links[::-1]):
        _link("A-1", item, **link)

    assert _found(twin.same(FIND, DB, on_date=DAY)) == [("A-1", by_phone, 2, "전화 일치")]


def test_한_줄에서_갈리면_받는_사람_전화부터_본다(twin: Twin) -> None:
    _order("홍길동", NO_PHONE.replace("9", "8"))
    second, first = _order("이영희", OTHER_PHONE), _order("이영희", PHONE)
    _link("A-1", 1, phone=PHONE, orderer_phone=OTHER_PHONE, name="홍길동")
    _link("A-2", 1, orderer_phone=OTHER_PHONE, name="홍길동")

    assert _found(twin.same(FIND, DB, on_date=DAY)) == [("A-1", first, 1, "전화 일치"), ("A-2", second, 1, "전화 일치")]


def test_전화나_이름이_같은_주문이_둘이면_먼저_읽은_주문이다(twin: Twin) -> None:
    first = _order(" 홍길동 ", PHONE)
    _order("홍길동", PHONE)
    _link("A-1", 1, phone=PHONE)
    _link("A-2", 1, name="홍길동")

    seen = twin.same(FIND, DB, on_date=DAY)

    assert [row[1] for row in _found(seen)] == [first, first]
    assert [row["customer"] for row in seen.result] == [" 홍길동 ", "홍길동"]


@pytest.mark.parametrize(("customer", "phone"), [("", ""), ("  ", "번호 없음"), ("", PHONE), ("홍길동", "")])
def test_전화나_이름이_빈_주문도_같다(twin: Twin, customer: str, phone: str) -> None:
    _order(customer, phone)
    _link("A-1", 1, phone=PHONE)
    _link("A-2", 1, name="홍길동")
    _link("A-3", 1, name="", phone="", orderer_phone="", copied=False)

    assert len(twin.same(FIND, DB, on_date=DAY).result) == (1 if phone == PHONE or customer == "홍길동" else 0)


@pytest.mark.parametrize("plant", [
    lambda: _link("A-1", 1, phone=PHONE),
    lambda: _link("A-1", 1, _order("홍길동", PHONE), phone=PHONE),
], ids=["실측 없음", "이미 붙음"])
def test_기다리는_주문이_없으면_빈_목록이다(twin: Twin, plant: Callable[[], Any]) -> None:
    plant()

    assert twin.same(FIND, DB, on_date=DAY).result == []


@pytest.mark.parametrize("copied", ["recipient_name", "recipient_phone_digits", "orderer_phone_digits"])
def test_한_칸이라도_옮겨_적은_줄은_원본에서_다시_찾지_않는다(twin: Twin, copied: str) -> None:
    _order("홍길동", PHONE)
    row = db_session.get(ExternalOrderLink, _link("A-1", 1, phone=PHONE, copied=False))
    setattr(row, copied, "이영희" if copied == "recipient_name" else NO_PHONE)
    db_session.flush()

    assert twin.same(FIND, DB, on_date=DAY).result == []


def test_주문번호가_같아도_다른_곳_주문은_끝났는지_볼_때_빼고_본다(twin: Twin) -> None:
    _order("홍길동", PHONE)
    _link("A-1", 1, phone=PHONE, status="PURCHASE_DECIDED")
    _link("A-1", 2, channel="OTHER")

    assert twin.same(FIND, DB, on_date=DAY).result == []


def test_집은_먼저_들어온_차례로_나온다(twin: Twin) -> None:
    linked = _order("홍길동", PHONE)
    _link("A-0", 1, linked, phone=PHONE)
    waiting = _order("홍길동", PHONE)
    first = _link("A-2", 1, phone=PHONE, copied=False)
    second = _link("A-1", 1, name="홍길동")
    _link("A-2", 2, phone=PHONE)
    for item in range(2):
        _link(None, item + 1, phone=PHONE, copied=bool(item))

    seen = twin.same(FIND, DB, on_date=DAY)

    assert _found(seen)[:2] == [("A-2", waiting, 2, "전화 일치"), ("A-1", waiting, 1, "수령인명 일치")]
    assert [row["link_id"] for row in seen.result][:2] == [first, second]
    assert _found(seen)[2][0] == ""


def test_끝난_집은_빼고_까닭마다_따로_센다(twin: Twin) -> None:
    alive, canceled, closed = (_order("홍길동", f"0103333000{index}") for index in range(3))
    _link("L-1", 1, phone="01033330000", claim="CANCEL_DONE")
    _link("L-1", 2)
    _link("L-2", 1, phone="01033330000", status="PURCHASE_DECIDED")
    _link("L-2", 2)
    _link("L-3", 1, phone="01033330001", claim="CANCEL_DONE", status="CANCELED")
    _link("L-3", 2, claim="RETURN_DONE", status="RETURNED")
    _link("L-4", 1, phone="01033330002", status=" purchase_decided ")
    _link("L-5", 1, phone="01033330002", status="처음 보는 상태")
    _link("L-6", 1, phone="01033330002", status="PURCHASE_DECIDED")
    _link("L-7", 1, phone="01033330000", claim="CANCEL_DONE")

    def tell(function: Callable, session: Any) -> list[Any]:
        out = function(session, on_date=DAY)
        return [list(out), out.excluded_claims, out.excluded_closed, sorted(out.closed_order_ids)]

    told = twin.same(runner(FIND, [tell]), DB).result[0]

    assert [(row["order_no"], row["order_id"]) for row in told[0]] == [("L-1", alive), ("L-2", alive), ("L-5", closed)]
    assert told[1:] == [2, 2, [closed]]
    assert canceled not in told[3]


@pytest.mark.parametrize("snapshot", [
    None, "글자", {}, {"productOrderStatus": "CANCELED"}, {"productOrder": "글자", "productOrderStatus": "RETURNED"},
    {"productOrder": {}, "productOrderStatus": "PURCHASE_DECIDED"},
    {"productOrder": {"productOrderStatus": "PAYED"}, "productOrderStatus": "CANCELED"},
    {"productOrder": {"productOrderStatus": None}}])
def test_끝난_상품주문을_같게_가른다(twin: Twin, snapshot: Any) -> None:
    twin.same("bulk_dispatch:_is_closed_snapshot", snapshot)


def test_옛_줄은_최신_것부터_정한_수까지만_보고_넘치면_알린다(
        twin: Twin, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture) -> None:
    order_id = _order("홍길동", PHONE)
    for index in range(3):
        _link(f"A-{index}", 1, phone=PHONE, copied=False, status="PURCHASE_DECIDED" if index == 1 else "PAYED",
              claim="CANCEL_DONE" if index == 2 else "")
    _link("A-9", 1, phone=PHONE, days=2)

    def told(cap: int) -> list[str]:
        caplog.clear()
        for module in (old_bulk, unlinked_matches):
            monkeypatch.setattr(module, "UNLINKED_SCAN_CAP", cap)
        found = _found(twin.same(FIND, DB, on_date=DAY))
        assert found == [(f"A-{no}", order_id, 1, "전화 일치") for no in ([9] if cap < 3 else [0, 9])]
        sides: list[list[str]] = [[], []]
        for record in caplog.records:
            if record.name == "foms.services.integrations.naver_commerce.bulk_dispatch":
                sides[record.filename != "bulk_dispatch.py"].append(f"{record.levelname} {record.getMessage()}")
        assert sides[0] == sides[1]
        return sides[1]

    with caplog.at_level(logging.INFO):
        assert [sum(line.startswith("WARNING") for line in told(cap)) for cap in (2, 3, 4)] == [1, 1, 0]


def test_저절로_발송이_남기는_로그가_같다(twin: Twin, caplog: pytest.LogCaptureFixture) -> None:
    _houses()
    name = "foms.services.integrations.naver_commerce.auto_dispatch"
    with caplog.at_level(logging.INFO, logger=name):
        twin.same(RUN, DB, now=NOW, on_date=HOLIDAY)
        twin.same(RUN, DB, now=NOW, on_date="2026-09-16")
        twin.queue_on = False
        twin.same(RUN, DB, now=NOW)
        twin.queue_on = True
        twin.same(RUN, DB, now=NOW)
        twin.same(RUN, DB, now=NOW)

    lines = [f"{record.levelname} {record.getMessage()}" for record in caplog.records if record.name == name]
    assert len(lines) == 10
    assert lines[::2] == lines[1::2]
