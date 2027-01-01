"""PostgreSQL 두 연결 — 네이버 주문 줄의 표시를 적을 때 다른 사람이 적은 표시를 지우지 않는다.

발송 · 취소 · 반품 표시, 수집이 읽어 온 클레임, 화면의 체크가 한 칸(``triage_state``)에 함께 들어 있다.
네이버가 답하는 사이에 다른 쪽이 표시를 적어도 둘 다 남아야 하고, 두 번 겹쳐 읽어도 취소 알림은 한 번만 가야 한다.

실행: ``FOMS_TEST_DATABASE_URL`` 이 로컬 PG 를 가리킬 때만(없으면 conftest 가 skip).
"""

from __future__ import annotations

import contextlib
import copy
import threading
import uuid
from collections.abc import Callable, Iterator
from datetime import datetime, timedelta, timezone
from typing import Any, NamedTuple, Optional

import pytest
from sqlalchemy import event, text
from sqlalchemy.exc import OperationalError
from werkzeug.security import generate_password_hash

from foms.services.integrations.naver_commerce import claim_watch, fulfillment, ingest, promotion
from models import ExternalOrderLink, Notification, Order, User
from tests.postgres._helpers import pg_session, wait_until_someone_waits
from tests.support.pg_row_lock_race import pg_app  # noqa: F401

NOW = datetime(2026, 12, 16, 5, 0)


class Code(NamedTuple):
    """옛 코드와 새 코드에서 같은 일을 하는 함수들."""

    confirm: Callable[..., Any] = fulfillment.confirm_place_order
    dispatch: Callable[..., Any] = fulfillment.dispatch_order
    cancel: Callable[..., Any] = fulfillment.cancel_order
    request_return: Callable[..., Any] = fulfillment.request_return
    approve_return: Callable[..., Any] = fulfillment.approve_return
    reject_return: Callable[..., Any] = fulfillment.reject_return
    approve_cancel: Callable[..., Any] = fulfillment.approve_cancel
    refresh: Callable[..., Any] = claim_watch.refresh_claims
    sweep: Callable[..., Any] = ingest.sync_naver_orders
    promote: Callable[..., Any] = promotion.promote_link_to_order


class Job(NamedTuple):
    """네이버에 보내는 일 하나. 끝난 뒤 남아야 하는 표시의 자리와, 누르기 전의 클레임 · 발주확인 · 표시."""

    run: Callable[[Code, Any, Any, int], Any]
    mark: tuple[str, str]
    claim: str = ""
    place: str = "OK"
    before: dict[str, Any] = {}


JOBS = {
    "발주확인": Job(lambda code, s, naver, link: code.confirm(s, naver, link_id=link), ("fulfillment", "place_confirmed_at"),
                place="NOT_YET"),
    "발송": Job(lambda code, s, naver, link: code.dispatch(s, naver, link_id=link), ("fulfillment", "dispatched_at")),
    "판매자 취소": Job(
        lambda code, s, naver, link: code.cancel(s, naver, link_id=link, reason="INTENT_CHANGED"), ("fulfillment", "canceled_at")),
    "취소 승인": Job(
        lambda code, s, naver, link: code.approve_cancel(s, naver, link_id=link), ("cancel", "approved_at"), "CANCEL_REQUEST"),
    "반품 접수": Job(
        lambda code, s, naver, link: code.request_return(s, naver, link_id=link, reason="INTENT_CHANGED"),
        ("return", "requested_at"), before={"fulfillment": {"dispatched_at": "2026-12-10T05:00:00"}}),
    "반품 승인": Job(
        lambda code, s, naver, link: code.approve_return(s, naver, link_id=link), ("return", "approved_at"), "RETURN_REQUEST"),
    "반품 거부": Job(
        lambda code, s, naver, link: code.reject_return(s, naver, link_id=link, reason="이미 시공을 마쳤습니다."),
        ("return", "rejected_at"), "RETURN_REQUEST"),
}


class Naver:
    """네이버 창구를 흉내 낸다. ``meanwhile`` 은 네이버가 답하는 사이에 딱 한 번, ``each_time`` 은 물을 때마다 일어나는 일이다."""

    def __init__(self, details: dict[str, dict], meanwhile: Optional[Callable[[], None]] = None,
                 changed: Optional[list[dict]] = None, on_new: Optional[Callable[[], None]] = None,
                 each_time: Callable[[], None] = lambda: None, refuses: str = "") -> None:
        self.details = details
        self.meanwhile = meanwhile
        self.changed = changed or []
        self.on_new = on_new
        self.each_time = each_time
        self.refuses = refuses

    def _wait_for_answer(self) -> None:
        self.each_time()
        meanwhile, self.meanwhile = self.meanwhile, None
        if meanwhile is not None:
            meanwhile()

    def _all_done(self, ids: list[str]) -> dict[str, Any]:
        self._wait_for_answer()
        return {"data": {"successProductOrderIds": [str(x) for x in ids if x != self.refuses],
                         "failProductOrderInfos": [{"productOrderId": x, "message": "안 됩니다"} for x in ids if x == self.refuses]}}

    def get_last_changed_statuses(self, start: Any, end: Any) -> list[dict]:
        return self.changed

    def get_product_orders(self, ids: list[str]) -> list[dict]:
        if self.on_new is not None and not set(ids) <= set(self.details):
            self.on_new()
            return []
        self._wait_for_answer()
        return [copy.deepcopy(self.details[str(x)]) for x in ids if str(x) in self.details]

    def confirm_place_orders(self, ids: list[str]) -> dict[str, Any]:
        return self._all_done(ids)

    def dispatch_product_orders(self, rows: list[dict]) -> dict[str, Any]:
        return self._all_done([row["productOrderId"] for row in rows])

    def _one(self, product_order_id: str, **_: Any) -> dict[str, Any]:
        return self._all_done([product_order_id])

    request_cancel_product_order = _one
    request_return_product_order = _one
    approve_return_product_order = _one
    approve_cancel_product_order = _one
    reject_return_product_order = _one


def detail_of(external_id: str, order_no: str, claim: str, place: str) -> dict[str, Any]:
    product_order: dict[str, Any] = {
        "productOrderId": external_id, "productOrderStatus": "PAYED", "placeOrderStatus": place,
        "productName": "붙박이장", "totalPaymentAmount": 500000,
        "shippingAddress": {"name": "홍길동", "tel1": "010-0000-0000", "baseAddress": "서울 강남구 1", "detailedAddress": "101호"},
    }
    detail: dict[str, Any] = {"order": {"orderId": order_no, "ordererName": "홍길동"}, "productOrder": product_order}
    if claim:
        product_order.update(claimStatus=claim, claimType=claim.split("_")[0])
        detail["cancel" if claim.startswith("CANCEL") else "return"] = {"claimStatus": claim}
    return detail


class House(NamedTuple):
    link: int
    external_id: str
    detail: dict[str, Any]


@pytest.fixture(name="house_of")
def _house_of(pg_engine) -> Iterator[Callable[..., House]]:
    """주문 하나와 그 주문에 붙은 네이버 줄 하나를 만든다. 알림을 받을 관리자도 한 사람 둔다."""
    session = pg_session(pg_engine)

    def make(claim: str = "", place: str = "OK", before: Optional[dict[str, Any]] = None) -> House:
        tail = uuid.uuid4().hex[:8]
        session.add(User(username=f"naver-{tail}", password=generate_password_hash("x"), name="김철수", role="ADMIN", is_active=True))
        order = Order(received_date="2026-12-01", customer_name="홍길동", phone="010-0000-0000", address="서울 강남구 1",
                      product="붙박이장", status="RECEIVED", is_erp_order=True, structured_data={})
        session.add(order)
        session.flush()
        detail = detail_of(f"PO-{tail}", f"N-{tail}", claim, place)
        link = ExternalOrderLink(channel="NAVER", external_id=f"PO-{tail}", external_order_no=f"N-{tail}", order_id=order.id,
                                 sync_status="LINKED", place_order_status=place, raw_snapshot=detail, triage_state=before or {})
        session.add(link)
        session.commit()
        return House(int(link.id), f"PO-{tail}", detail)

    yield make
    session.close()


def save(pg_engine, work: Callable[[Any], Any]) -> None:
    """새 연결에서 ``work`` 를 하고 저장한다."""
    session = pg_session(pg_engine)
    try:
        work(session)
        session.commit()
    finally:
        session.close()


def marks(pg_engine, link_id: int) -> dict[str, Any]:
    session = pg_session(pg_engine)
    try:
        return dict(session.get(ExternalOrderLink, link_id).triage_state or {})
    finally:
        session.close()


def check_by_someone(pg_engine, link_id: int) -> None:
    """그사이 다른 사람이 화면에서 옮겨 적었다는 체크를 켠다."""
    with pg_engine.begin() as conn:
        conn.execute(text("UPDATE external_order_links SET triage_state = COALESCE(triage_state, '{}'::jsonb)"
                          " || '{\"checked\": true}'::jsonb WHERE id = :id"), {"id": link_id})


@pytest.fixture(name="code")
def _code() -> Code:
    return Code()


def collect(pg_engine, code: Code, house: House, meanwhile: Optional[Callable[[], None]] = None) -> None:
    """수집이 이 줄의 상세를 받아 적는다. ``meanwhile`` 은 네이버가 답하는 사이에 일어나는 일이다."""
    naver = Naver({house.external_id: house.detail}, meanwhile)
    save(pg_engine, lambda s: code.refresh(s, client=naver, changed=[{"productOrderId": house.external_id}], now=NOW))


@pytest.mark.parametrize("name", JOBS)
def test_a_job_keeps_what_others_wrote_while_naver_was_answering(pg_engine, house_of, code, name):
    """보내는 일이 네이버의 답을 기다리는 사이 다른 사람이 켠 체크가 남는다."""
    job = JOBS[name]
    house = house_of(job.claim, job.place, job.before)
    naver = Naver({house.external_id: house.detail}, lambda: check_by_someone(pg_engine, house.link))
    save(pg_engine, lambda s: job.run(code, s, naver, house.link))

    left = marks(pg_engine, house.link)
    axis, key = job.mark
    assert left.get(axis, {}).get(key), f"{name} 표시가 없다: {left}"
    assert left.get("checked") is True, f"{name} 이(가) 다른 사람의 체크를 지웠다"


def second_line(pg_engine, house: House) -> House:
    """같은 집에 상품을 하나 더 붙인다."""
    session = pg_session(pg_engine)
    try:
        first = session.get(ExternalOrderLink, house.link)
        detail = copy.deepcopy(house.detail)
        detail["productOrder"]["productOrderId"] = f"{house.external_id}-2"
        second = ExternalOrderLink(channel="NAVER", external_id=f"{house.external_id}-2", external_order_no=first.external_order_no,
                                   order_id=first.order_id, sync_status="LINKED", place_order_status=first.place_order_status,
                                   raw_snapshot=detail, triage_state=copy.deepcopy(first.triage_state))
        session.add(second)
        session.commit()
        return House(int(second.id), second.external_id, detail)
    finally:
        session.close()


def is_free(pg_engine, *houses: House) -> bool:
    """지금 다른 사람이 이 줄들을 고칠 수 있는가."""
    try:
        with pg_engine.begin() as conn:
            conn.execute(text("SELECT id FROM external_order_links WHERE id = ANY(:ids) FOR UPDATE NOWAIT"),
                         {"ids": [house.link for house in houses]})
    except OperationalError:
        return False
    return True


def approvable(house: House) -> dict[str, Any]:
    """반품 요청이 걸려 승인할 수 있게 된 뒤의 상세."""
    return detail_of(house.external_id, house.detail["order"]["orderId"], "RETURN_REQUEST", "OK")


@pytest.mark.parametrize(("name", "approve", "refused"), [
    ("판매자 취소", False, True), ("반품 승인", False, False), ("반품 접수", True, False)])
def test_a_job_holds_no_line_while_naver_is_answering(pg_engine, house_of, code, name, approve, refused):
    """상품이 둘인 집에서, 한 상품의 표시를 적어 잠근 채 다음 상품을 네이버에 묻지 않는다."""
    job = JOBS[name]
    first = house_of(job.claim, job.place, job.before)
    second = second_line(pg_engine, first)
    free: list[bool] = []
    naver = Naver({h.external_id: approvable(h) if approve else h.detail for h in (first, second)},
                  each_time=lambda: free.append(is_free(pg_engine, first, second)), refuses=second.external_id if refused else "")

    def send(session: Any) -> None:
        with contextlib.suppress(RuntimeError):
            if approve:
                code.request_return(session, naver, link_id=first.link, reason="INTENT_CHANGED", approve=True)
            else:
                job.run(code, session, naver, first.link)

    save(pg_engine, send)
    assert len(free) >= 3 and all(free), f"{name}: 네이버가 답하는 동안 줄을 잡고 있었다 {free}"
    axis, key = ("return", "approved_at") if approve else job.mark
    assert marks(pg_engine, first.link)[axis][key]
    after = marks(pg_engine, second.link)
    assert after["fulfillment"]["last_error"] == "안 됩니다" if refused else after[axis][key]


@pytest.mark.parametrize(("name", "addon_is_first"), [
    ("판매자 취소", False), ("취소 승인", False), ("반품 접수", False), ("반품 승인", False), ("반품 거부", False),
    ("발주확인", True), ("발송", True)])
def test_a_job_locks_the_lines_of_a_house_in_number_order(pg_engine, house_of, code, name, addon_is_first):
    """수집이 앞 번호 줄을 잡고 있으면, 뒤 번호 줄을 쥔 채 기다리지 않는다.

    수집은 번호 차례로 잠근다. 보내는 일이 네이버에 보낸 차례(추가상품과 본품의 차례)대로 잠그면 서로 기다리다 한쪽이
    실패하고, 네이버에는 이미 보낸 일의 표시가 사라진다.
    """
    job = JOBS[name]
    first = house_of(job.claim, job.place, job.before)
    second = second_line(pg_engine, first)
    addon = first if addon_is_first else second
    with pg_engine.begin() as conn:
        conn.execute(text("UPDATE external_order_links SET raw_snapshot = "
                          "jsonb_set(raw_snapshot, '{productOrder,productClass}', '\"추가구성상품\"') WHERE id = :id"), {"id": addon.link})
    addon.detail["productOrder"]["productClass"] = "추가구성상품"
    naver = Naver({h.external_id: h.detail for h in (first, second)})
    collecting = pg_session(pg_engine)
    sending = threading.Thread(target=save, args=(pg_engine, lambda s: job.run(code, s, naver, first.link)))
    try:
        collecting.execute(text("SELECT id FROM external_order_links WHERE id = :id FOR UPDATE"), {"id": first.link})
        sending.start()
        assert wait_until_someone_waits(collecting), f"{name} 이(가) 앞 번호 줄을 기다리지 않았다"
        collecting.execute(text("SELECT id FROM external_order_links WHERE id = :id FOR UPDATE NOWAIT"), {"id": second.link})
    finally:
        collecting.rollback()
        collecting.close()
        sending.join(20)

    axis, key = job.mark
    for house in (first, second):
        assert marks(pg_engine, house.link)[axis][key]


def test_collecting_keeps_what_a_job_wrote(pg_engine, house_of, code):
    """수집이 상세를 받아 오는 사이 끝난 발송의 표시가 남는다."""
    house = house_of()
    naver = Naver({house.external_id: house.detail})
    collect(pg_engine, code, house, lambda: save(pg_engine, lambda s: code.dispatch(s, naver, link_id=house.link)))

    left = marks(pg_engine, house.link)
    assert left["fulfillment"]["dispatched_at"]
    assert left["claim_sync"]["refreshed_at"]


def test_two_overlapping_reads_tell_people_once(pg_engine, house_of, code):
    """같은 취소를 두 곳에서 겹쳐 읽어도 알림은 한 번만 간다."""
    house = house_of("CANCEL_REQUEST")
    session = pg_session(pg_engine)
    try:
        before = session.query(Notification).count()
        session.rollback()
        collect(pg_engine, code, house, lambda: collect(pg_engine, code, house))
        assert session.query(Notification).count() - before == 1
    finally:
        session.close()
    assert marks(pg_engine, house.link)["claim_sync"]["notified_status"] == "CANCEL_REQUEST"


def test_collecting_takes_the_order_before_its_line(pg_engine, house_of, code):
    """주문을 잠근 사람이 있으면, 네이버 줄을 쥔 채 그 주문을 기다리지 않는다.

    결제를 붙이고 떼는 일은 주문을 잠근 뒤 네이버 줄을 고친다. 차례가 다르면 서로 기다리다 한쪽이 실패한다.
    """
    house = house_of("CANCEL_REQUEST")
    attaching = pg_session(pg_engine)
    reading = threading.Thread(target=collect, args=(pg_engine, code, house))
    try:
        attaching.execute(text("SELECT o.id FROM orders o JOIN external_order_links l ON l.order_id = o.id"
                               " WHERE l.id = :id FOR UPDATE OF o"), {"id": house.link})
        reading.start()
        assert wait_until_someone_waits(attaching), "수집이 주문을 기다리지 않았다"
        attaching.execute(text("SELECT id FROM external_order_links WHERE id = :id FOR UPDATE NOWAIT"), {"id": house.link})
    finally:
        attaching.rollback()
        attaching.close()
        reading.join(20)
    assert marks(pg_engine, house.link)["claim_sync"]["notified_status"] == "CANCEL_REQUEST"


def test_locks_on_several_lines_are_asked_in_number_order(pg_engine, house_of, code):
    """여러 줄을 잠그는 물음에는 번호 차례가 적혀 있다.

    적지 않으면 PostgreSQL 은 읽히는 대로 잠근다. 거의 늘 번호 차례로 읽혀서, 겹쳐 보는 시험으로는 빠진 것이 드러나지 않는다.
    """
    house = house_of("CANCEL_REQUEST")
    naver = Naver({house.external_id: house.detail})
    asked: list[str] = []

    def note(_conn: Any, _cursor: Any, statement: str, *_: Any) -> None:
        if " FOR " in statement:
            asked.append(" ".join(statement.split()).rpartition(" ORDER BY ")[2])

    event.listen(pg_engine, "before_cursor_execute", note)
    try:
        collect(pg_engine, code, house)
        by_collecting = list(asked)
        asked.clear()
        save(pg_engine, lambda s: code.approve_cancel(s, naver, link_id=house.link))
    finally:
        event.remove(pg_engine, "before_cursor_execute", note)
    assert by_collecting == ["orders.id FOR KEY SHARE", "external_order_links.id FOR UPDATE"]
    assert set(asked) == {"external_order_links.id FOR UPDATE"}


def test_collecting_waits_for_a_mark_that_is_being_written(pg_engine, house_of, code):
    """발송이 표시를 적고 아직 저장하지 않았으면, 기다렸다가 그 표시에 더한다."""
    house = house_of()
    sending = pg_session(pg_engine)
    reading = threading.Thread(target=collect, args=(pg_engine, code, house))
    try:
        code.dispatch(sending, Naver({house.external_id: house.detail}), link_id=house.link)
        sending.flush()
        reading.start()
        assert wait_until_someone_waits(sending), "수집이 발송을 기다리지 않았다"
        sending.commit()
    finally:
        sending.close()
        reading.join(20)
    left = marks(pg_engine, house.link)
    assert left["fulfillment"]["dispatched_at"]
    assert left["claim_sync"]["refreshed_at"]


def test_collecting_does_not_hold_the_order_while_asking_naver(pg_engine, house_of, code):
    """새 주문의 상세를 네이버에 묻는 동안에는 취소를 반영할 줄과 그 주문을 잡고 있지 않는다."""
    house = house_of("CANCEL_REQUEST")
    seen: list[bool] = []

    def someone_writes() -> None:
        with pg_engine.begin() as conn:
            conn.execute(text("SET LOCAL lock_timeout = '500ms'"))
            conn.execute(text("SELECT o.id FROM orders o JOIN external_order_links l ON l.order_id = o.id"
                              " WHERE l.id = :id FOR UPDATE"), {"id": house.link})
        seen.append(True)

    naver = Naver({house.external_id: house.detail}, on_new=someone_writes, changed=[
        {"productOrderId": house.external_id, "productOrderStatus": "PAYED"},
        {"productOrderId": "PO-NEW", "productOrderStatus": "PAYED"},
    ])
    session = pg_session(pg_engine)
    try:
        end = datetime(2026, 12, 16, 14, 0, tzinfo=timezone.utc)
        code.sweep(session, client=naver, start=end - timedelta(hours=1), end=end, now=NOW)
        session.commit()
    finally:
        session.close()
    assert seen == [True]


def test_the_check_on_screen_waits_for_a_job(pg_engine, pg_app, house_of, code):  # noqa: F811
    """발송이 표시를 적는 중에 누른 화면의 체크는 기다렸다가, 발송 표시를 지우지 않고 더한다."""
    house = house_of()
    session = pg_session(pg_engine)
    answers: list[int] = []
    try:
        user = session.query(User).filter(User.role == "ADMIN", User.is_active.is_(True)).order_by(User.id.desc()).first()
        login = {"user_id": user.id, "username": user.username, "role": user.role, "sv": user.session_version}
        session.rollback()
        link = session.query(ExternalOrderLink).filter(ExternalOrderLink.id == house.link).with_for_update().one()
        link.triage_state = {"fulfillment": {"dispatched_at": NOW.isoformat()}}
        session.flush()

        def press() -> None:
            with pg_app.test_client() as client:
                with client.session_transaction() as saved:
                    saved.update(login)
                answers.append(client.post(f"/admin/naver-ingest/{house.link}/dock-state", json={"checked": True}).status_code)

        person = threading.Thread(target=press)
        person.start()
        assert wait_until_someone_waits(session), "화면의 체크가 기다리지 않았다"
        session.commit()
        person.join(20)
    finally:
        session.close()
    assert answers == [200]
    left = marks(pg_engine, house.link)
    assert left["checked"] is True
    assert left["fulfillment"]["dispatched_at"] == NOW.isoformat()
