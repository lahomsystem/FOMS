"""PostgreSQL 두 연결 — 네이버 주문의 줄을 잡은 채 네이버를 기다리지 않고, 주문 만들기도 같은 차례로 줄을 잡는다.

한 집에는 보낼 수 없는 줄이 섞여 있기도 하다(이미 취소가 걸린 줄, 그사이 상태가 바뀐 줄, 지난번에 실패한 줄). 그 줄의
까닭을 네이버에 묻기 전에 적으면 답을 기다리는 동안 줄을 잡고 있게 되고, 그 줄을 기다리는 수집 때문에 같은 주문을 저장하는
사람까지 멈춘다.

실행: ``FOMS_TEST_DATABASE_URL`` 이 로컬 PG 를 가리킬 때만(없으면 conftest 가 skip).
"""

from __future__ import annotations

import contextlib
import json
import threading
from typing import Any, NamedTuple

import pytest
from sqlalchemy import text

from models import ExternalOrderLink, User
from tests.postgres._helpers import pg_session, wait_until_someone_waits
from tests.postgres.test_naver_link_marks_lock_pg import (  # noqa: F401
    JOBS,
    House,
    Naver,
    _code,
    _house_of,
    detail_of,
    is_free,
    marks,
    save,
    second_line,
)


def set_snapshot(pg_engine, house: House, detail: dict[str, Any]) -> House:
    """줄에 모아 둔 원본을 ``detail`` 로 바꾼다."""
    with pg_engine.begin() as conn:
        conn.execute(text("UPDATE external_order_links SET raw_snapshot = CAST(:detail AS jsonb) WHERE id = :id"),
                     {"detail": json.dumps(detail, ensure_ascii=False), "id": house.link})
    return house._replace(detail=detail)


class Mixed(NamedTuple):
    """보낼 수 없는 줄이 섞인 집. 그 줄에 모아 둔 클레임, 네이버가 답하는 지금 클레임, 까닭이 적히는 자리."""

    saved: str
    now: str
    reason: tuple[str, str]


MIXED = {
    "판매자 취소": Mixed("CANCEL_REQUEST", "CANCEL_REQUEST", ("fulfillment", "last_error")),
    "반품 접수": Mixed("RETURN_REQUEST", "RETURN_REQUEST", ("return", "failed_reason")),
    "취소 승인": Mixed("CANCEL_REQUEST", "CANCEL_DONE", ("cancel", "approve_skipped_reason")),
    "반품 거부": Mixed("RETURN_REQUEST", "RETURN_DONE", ("fulfillment", "last_error")),
}


@pytest.mark.parametrize("refused", [False, True])
@pytest.mark.parametrize("name", MIXED)
def test_a_line_that_cannot_be_sent_is_marked_after_the_answers(pg_engine, house_of, code, name, refused):
    """보낼 수 없는 줄이 섞인 집도 네이버가 답하는 동안 줄을 잡고 있지 않는다. 까닭은 다 보낸 뒤에 적힌다."""
    job, mixed = JOBS[name], MIXED[name]
    good = house_of(job.claim, job.place, job.before)
    other = second_line(pg_engine, good)
    order_no = good.detail["order"]["orderId"]
    set_snapshot(pg_engine, other, detail_of(other.external_id, order_no, mixed.saved, job.place))
    free: list[bool] = []
    naver = Naver({good.external_id: good.detail, other.external_id: detail_of(other.external_id, order_no, mixed.now, job.place)},
                  each_time=lambda: free.append(is_free(pg_engine, good, other)), refuses=good.external_id if refused else "")

    def send(session: Any) -> None:
        with pytest.raises(RuntimeError, match=other.external_id):
            job.run(code, session, naver, good.link)

    save(pg_engine, send)
    assert free and all(free), f"{name}: 네이버가 답하는 동안 줄을 잡고 있었다 {free}"
    axis, key = mixed.reason
    left = marks(pg_engine, other.link)
    assert left[axis][key] and left["fulfillment"]["last_error"], f"{name}: 보내지 않은 까닭이 없다 {left}"
    axis, key = ("fulfillment", "last_error") if refused else job.mark
    assert marks(pg_engine, good.link)[axis][key]


@pytest.mark.parametrize("name", MIXED)
def test_a_house_with_nothing_to_send_says_why(pg_engine, house_of, code, name):
    """보낼 수 없는 줄만 남은 집은 한 건도 보내지 않고, 줄마다 까닭을 적는다."""
    job, mixed = JOBS[name], MIXED[name]
    house = house_of(mixed.saved, job.place, job.before)
    naver = Naver({house.external_id: detail_of(house.external_id, house.detail["order"]["orderId"], mixed.now, job.place)})

    def send(session: Any) -> None:
        with pytest.raises(RuntimeError):
            job.run(code, session, naver, house.link)

    save(pg_engine, send)
    left = marks(pg_engine, house.link)
    axis, key = mixed.reason
    assert left[axis][key] and left["fulfillment"]["last_error"], f"{name}: 보내지 않은 까닭이 없다 {left}"
    axis, key = job.mark
    assert not left.get(axis, {}).get(key)


def never_ask() -> None:
    pytest.fail("네이버에 물었다")


def test_a_return_refused_for_a_missing_addon_says_why_on_every_line(pg_engine, house_of, code):
    """구매확정된 추가구성상품이 남아 한 건도 보내지 않을 때도, 미리 뺀 줄의 까닭이 함께 남는다."""
    job = JOBS["반품 접수"]
    good = house_of(job.claim, job.place, job.before)
    other = second_line(pg_engine, good)
    addon = second_line(pg_engine, other)
    order_no = good.detail["order"]["orderId"]
    set_snapshot(pg_engine, other, detail_of(other.external_id, order_no, "RETURN_REQUEST", job.place))
    decided = detail_of(addon.external_id, order_no, "", job.place)
    decided["productOrder"].update(productClass="추가구성상품", productOrderStatus="PURCHASE_DECIDED")
    set_snapshot(pg_engine, addon, decided)

    def send(session: Any) -> None:
        with pytest.raises(RuntimeError, match=f"대상에서 빠졌습니다.{addon.external_id}"):
            job.run(code, session, Naver({}, each_time=never_ask), good.link)

    save(pg_engine, send)
    assert "빠졌습니다" in marks(pg_engine, good.link)["return"]["failed_reason"]
    left = marks(pg_engine, other.link)
    assert "이미 취소·반품·교환이 걸린" in left["return"]["failed_reason"]
    assert left["fulfillment"]["last_error"] == left["return"]["failed_reason"]


def test_an_old_failure_is_cleared_when_nothing_is_left_to_send(pg_engine, house_of, code):
    """모두 발주확인된 집을 다시 누르면 네이버에 보내지 않고 옛 실패만 지운다."""
    house = house_of("", "OK", {"fulfillment": {"last_error": "지난번 실패", "last_error_action": "confirm"}})
    save(pg_engine, lambda session: code.confirm(session, Naver({}, each_time=never_ask), link_id=house.link))
    assert marks(pg_engine, house.link)["fulfillment"]["last_error"] == ""


@pytest.mark.parametrize("answer", ["받음", "거절", "오류"])
def test_an_old_failure_is_cleared_after_the_answer(pg_engine, house_of, code, answer):
    """이미 발주확인된 줄에 남은 옛 실패는, 나머지 줄의 답을 받은 뒤에 지운다. 네이버가 받지 않아도 지운다."""
    done = house_of("", "OK", {"fulfillment": {"last_error": "지난번 실패", "last_error_action": "confirm"}})
    waiting = second_line(pg_engine, done)
    with pg_engine.begin() as conn:
        conn.execute(text("UPDATE external_order_links SET place_order_status = 'NOT_YET', triage_state = '{}'::jsonb WHERE id = :id"),
                     {"id": waiting.link})
    set_snapshot(pg_engine, waiting, detail_of(waiting.external_id, done.detail["order"]["orderId"], "", "NOT_YET"))
    free: list[bool] = []

    def each_time() -> None:
        free.append(is_free(pg_engine, done, waiting))
        if answer == "오류":
            raise TimeoutError("네이버가 답하지 않습니다")

    naver = Naver({}, each_time=each_time, refuses=waiting.external_id if answer == "거절" else "")

    def send(session: Any) -> None:
        with contextlib.nullcontext() if answer == "받음" else pytest.raises(RuntimeError):
            code.confirm(session, naver, link_id=done.link)

    save(pg_engine, send)
    assert free == [True], "네이버가 답하는 동안 줄을 잡고 있었다"
    assert marks(pg_engine, done.link)["fulfillment"]["last_error"] == ""
    left = marks(pg_engine, waiting.link)["fulfillment"]
    assert left["place_confirmed_at"] if answer == "받음" else left["last_error"]


def without_order(pg_engine, *houses: House) -> int:
    """아직 주문으로 만들지 않은 줄로 바꾸고, 주문을 만들 사람의 번호를 준다."""
    session = pg_session(pg_engine)
    try:
        for house in houses:
            link = session.get(ExternalOrderLink, house.link)
            link.order_id, link.sync_status = None, "COLLECTED"
        session.commit()
        return int(session.query(User.id).order_by(User.id.desc()).first()[0])
    finally:
        session.close()


def order_of(pg_engine, house: House) -> Any:
    session = pg_session(pg_engine)
    try:
        return session.get(ExternalOrderLink, house.link).order_id
    finally:
        session.close()


def test_making_an_order_locks_the_lines_of_a_house_in_number_order(pg_engine, house_of, code):
    """뒤 번호 줄에서 [주문 만들기]를 눌러도, 그 줄을 쥔 채 앞 번호 줄을 기다리지 않는다."""
    first = house_of()
    second = second_line(pg_engine, first)
    person = without_order(pg_engine, first, second)
    collecting = pg_session(pg_engine)
    making = threading.Thread(target=save, args=(pg_engine, lambda s: code.promote(
        s, link_id=second.link, actor_user_id=person, owner_user_id=person)))
    try:
        collecting.execute(text("SELECT id FROM external_order_links WHERE id = :id FOR UPDATE"), {"id": first.link})
        making.start()
        assert wait_until_someone_waits(collecting), "주문 만들기가 앞 번호 줄을 기다리지 않았다"
        assert is_free(pg_engine, second), "주문 만들기가 뒤 번호 줄을 쥔 채 앞 번호 줄을 기다렸다"
    finally:
        collecting.rollback()
        collecting.close()
        making.join(20)
    assert order_of(pg_engine, first) and order_of(pg_engine, first) == order_of(pg_engine, second)


@pytest.mark.parametrize("whole_house", [True, False])
def test_making_an_order_and_canceling_both_finish(pg_engine, house_of, code, whole_house):
    """취소를 보내는 사이 같은 집으로 주문을 만들어도 둘 다 끝나고, 네이버에 보낸 취소의 표시가 남는다."""
    first = house_of()
    second = second_line(pg_engine, first)
    person = without_order(pg_engine, first, second)
    naver = Naver({house.external_id: house.detail for house in (first, second)})
    chosen = None if whole_house else [first.external_id]
    canceling = threading.Thread(target=save, args=(pg_engine, lambda s: code.cancel(
        s, naver, link_id=first.link, reason="INTENT_CHANGED", product_order_ids=chosen)))
    making = threading.Thread(target=save, args=(pg_engine, lambda s: code.promote(
        s, link_id=second.link, actor_user_id=person, owner_user_id=person)))
    ahead = pg_session(pg_engine)
    try:
        ahead.execute(text("SELECT id FROM external_order_links WHERE id = :id FOR UPDATE"), {"id": first.link})
        canceling.start()
        assert wait_until_someone_waits(ahead), "취소가 줄을 기다리지 않았다"
        making.start()
        assert wait_until_someone_waits(ahead, 2), "주문 만들기가 줄을 기다리지 않았다"
    finally:
        ahead.rollback()
        ahead.close()
        canceling.join(20)
        making.join(20)
    assert marks(pg_engine, first.link)["fulfillment"]["canceled_at"]
    assert ("canceled_at" in marks(pg_engine, second.link).get("fulfillment", {})) is whole_house
    assert order_of(pg_engine, first) and order_of(pg_engine, first) == order_of(pg_engine, second)


def test_pressing_make_order_twice_makes_one(pg_engine, house_of, code):
    """같은 집의 두 줄에서 겹쳐 눌러도 주문은 하나다. 나중 사람은 기다렸다가 먼저 만든 주문을 받는다."""
    first = house_of()
    second = second_line(pg_engine, first)
    person = without_order(pg_engine, first, second)
    answers: list[tuple[int, bool]] = []
    ahead = pg_session(pg_engine)
    late = threading.Thread(target=save, args=(pg_engine, lambda s: answers.append(code.promote(
        s, link_id=second.link, actor_user_id=person, owner_user_id=person))))
    try:
        made, created = code.promote(ahead, link_id=first.link, actor_user_id=person, owner_user_id=person)
        late.start()
        assert wait_until_someone_waits(ahead), "나중 사람이 기다리지 않았다"
        ahead.commit()
    finally:
        ahead.close()
        late.join(20)
    assert created and answers == [(made, False)]
