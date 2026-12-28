"""보낸 알림톡과 공유 링크를 주문에 적는 일이 옛 코드와 새 코드에서 같은지 본다."""

from __future__ import annotations

import copy
import datetime
import logging

import pytest
from sqlalchemy import update

from db import db_session
from foms.areas.alimtalk.service import history as new
from foms.services import kakao_alimtalk as old
from models import Order, OrderEvent, User
from tests.support.db_fixture import db  # noqa: F401 — 시험이 이름으로 받는 준비물

NOW = datetime.datetime(2026, 8, 13, 9, 0)
SD = {"parties": {"customer": {"name": "홍길동", "phone": "010-0000-1234"}}, "schedule": {"measurement": {"date": "2026-08-14", "time": "3시 30분"}}}
SHARE = {"kind": "bundle", "channel": "alimtalk", "share_id": 7, "error": None, "sent_by": None}
SENT = {"dedupe_key": "열쇠", "message_id": "M1", "error": None, "sent_by": None, "event_id": None}


@pytest.fixture
def both(db, monkeypatch, caplog):  # noqa: F811 — 불러온 준비물을 이름으로 받는다
    """같은 주문을 옛 코드와 새 코드로 적고, 답 · 주문에 남은 값 · 사건 · 기록을 견준다. 새 코드의 것을 돌려준다."""
    caplog.set_level(logging.INFO, logger="foms.services.kakao_alimtalk")
    for home in (old, new):
        monkeypatch.setattr(home, "now_utc_naive", lambda: NOW)

    def run(home, work, sd):
        order = Order(received_date=NOW.date(), customer_name="홍길동", phone="010-0000-1234", address="서울", product="가구",
                      is_erp_order=True, status="ERPORDER", structured_data=copy.deepcopy(sd))
        db_session.add(order)
        db_session.commit()
        number = order.id
        caplog.clear()
        answer = work(home, order)
        db_session.commit()
        db_session.expire_all()
        events = [(one.event_type, one.payload, one.created_by_user_id, one.created_at)
                  for one in db_session.query(OrderEvent).filter_by(order_id=number).order_by(OrderEvent.id)]
        said = repr((answer, db_session.get(Order, number).structured_data, events, [record.getMessage() for record in caplog.records]))
        return said.replace(f"order_id={number}", "order_id=N").replace(f":{number}:", ":N:"), answer, events, db_session.get(Order, number).structured_data

    def compare(work, sd=SD):
        before, after = run(old, work, sd), run(new, work, sd)
        assert after[0] == before[0]
        return after[1:]

    return compare


@pytest.fixture
def person(db):  # noqa: F811 — 불러온 준비물을 이름으로 받는다
    one = User(username="sender", password="x", name="이영희", role="STAFF")
    db_session.add(one)
    db_session.commit()
    return one.id


@pytest.mark.parametrize("more", [{}, {"kind": "drawing"}, {"kind": "estimate", "channel": "sms"}, {"share_id": None}, {"error": "network"}])
@pytest.mark.parametrize("sd", [SD, None, {"alimtalk_share": {"kind": "drawing"}}])
def test_share_history_same(both, more, sd):
    record, events, saved = both(lambda home, order: home.record_share_history(db_session, order, **{**SHARE, **more}), sd)
    assert saved["alimtalk_share"] == record and not events
    assert record["sent_at"] == (None if more.get("error") else NOW.isoformat())


def test_other_share_leaves_nothing_same(both):
    record, _, saved = both(lambda home, order: home.record_share_history(db_session, order, **{**SHARE, "kind": "photo"}))
    assert record is None and saved == SD


def test_share_keeps_what_others_saved_same(both):
    """적기 직전에 주문을 다시 읽어, 그사이 다른 곳에서 저장한 값을 덮지 않는다."""
    def work(home, order):
        assert order.structured_data == SD
        fresh = {**SD, "memo": "그사이 저장함"}
        db_session.execute(update(Order).where(Order.id == order.id).values(structured_data=fresh), execution_options={"synchronize_session": False})
        return home.record_share_history(db_session, order, **SHARE)

    assert both(work)[2]["memo"] == "그사이 저장함"


@pytest.mark.parametrize("who, name", [("있음", "이영희"), ("없음", None), ("저절로", None)])
def test_sender_name_same(both, person, who, name):
    """누가 보냈는지는 보낸 때의 이름으로 남는다. 저절로 보냈거나 없는 사람이면 비운다."""
    number = {"있음": person, "없음": 987654, "저절로": None}[who]
    record, _, _ = both(lambda home, order: home.record_share_history(db_session, order, **{**SHARE, "sent_by": number}))
    assert (record["sent_by"], record["sent_by_name"]) == (number, name)


@pytest.mark.parametrize("more", [{}, {"error": "network", "message_id": None}])
@pytest.mark.parametrize("by_hand", [True, False])
def test_measure_history_same(both, person, more, by_hand):
    values = {**SENT, **more, "sent_by": person if by_hand else None}
    _, events, saved = both(lambda home, order: home._record_history(db_session, order, **values))
    assert saved["alimtalk_measurement"]["sent_at"] == (None if more else NOW.isoformat())
    kind, payload, who, when = events[0]
    assert (kind, payload["manual"], who, when) == ("ALIMTALK_FAILED" if more else "ALIMTALK_SENT", by_hand, values["sent_by"], NOW)


@pytest.mark.parametrize("known", [True, False])
def test_reserved_event_same(both, known):
    """미리 만든 사건이 있으면 그것을 고치고, 없는 번호면 새로 만든다."""
    def work(home, order):
        event = OrderEvent(order_id=order.id, event_type="ALIMTALK_RESERVED", payload={}, created_at=NOW)
        db_session.add(event)
        db_session.flush()
        home._record_history(db_session, order, **{**SENT, "event_id": event.id if known else 987654})

    kinds = [event[0] for event in both(work)[1]]
    assert kinds == (["ALIMTALK_SENT"] if known else ["ALIMTALK_RESERVED", "ALIMTALK_SENT"])


@pytest.mark.parametrize("before, count", [
    ({}, 1), ("글", 1), ({"error": "no_valid_phone"}, 1), ({"dedupe_key": "같음"}, 1), ({"dedupe_key": "같음", "error": "brand_profile_missing"}, 1),
    ({"dedupe_key": "다름", "error": "no_valid_phone"}, 1), ({"dedupe_key": "같음", "error": "no_valid_phone"}, 0)])
def test_skip_written_once_same(both, before, count):
    """같은 일정을 같은 까닭으로 못 보낸 기록은 한 번만 남긴다."""
    def work(home, order):
        if isinstance(before, dict) and before.get("dedupe_key") == "같음":
            kept = {**before, "dedupe_key": home.build_dedupe_key(order.id, SD)}
        else:
            kept = before
        order.structured_data = {**SD, "alimtalk_measurement": kept}
        db_session.commit()
        home._record_skip(db_session, order, "no_valid_phone")

    assert len(both(work)[1]) == count


def test_skip_twice_same(both):
    assert len(both(lambda home, order: [home._record_skip(db_session, order, reason) for reason in ("no_valid_phone", "no_valid_phone", "brand_profile_missing")])[1]) == 2


@pytest.mark.parametrize("manual", [True, False])
@pytest.mark.parametrize("asked", ["열쇠", "다른 열쇠", None, ""])
@pytest.mark.parametrize("sent", [
    None, "글", {}, {"message_id": "M1"}, {"message_id": "", "dedupe_key": "열쇠"}, {"message_id": "M1", "dedupe_key": "열쇠"},
    {"message_id": "M1", "dedupe_key": "열쇠", "error": "network"}, {"message_id": "M1", "dedupe_key": None}, {"message_id": "M1", "draft_schedule": "같음"},
    {"message_id": "M1", "draft_schedule": "다름"}])
@pytest.mark.parametrize("schedule", [SD["schedule"], {}])
def test_already_sent_same(manual, asked, sent, schedule):
    sd = {**SD, "schedule": schedule}
    if isinstance(sent, dict) and sent.get("draft_schedule") == "같음":
        sent = {**sent, "draft_schedule": old.build_draft_schedule_signature(sd)}
    order = Order(structured_data={**sd, "alimtalk_measurement": sent})
    assert new._already_sent(order, asked, manual=manual) is old._already_sent(order, asked, manual=manual)
    assert new._already_sent(Order(), asked) is old._already_sent(Order(), asked) is False
    assert new._already_sent(order, asked) is old._already_sent(order, asked)


@pytest.mark.parametrize("value", [None, "", 7, "글", "2026-08-13T09:00:00", "2026-08-13"])
def test_history_time_same(value):
    assert new._parse_history_time(value) == old._parse_history_time(value)


@pytest.mark.parametrize("error", [None, "network"])
def test_draft_entry_same(monkeypatch, error):
    for home in (old, new):
        monkeypatch.setattr(home, "now_utc_naive", lambda: NOW)
    values = {"dedupe_key": "초안", "message_id": "M1", "error": error, "sent_by": 3, "sent_by_name": "이영희", "draft_schedule": "서명"}
    before, after = old.build_draft_history_entry(**values), new.build_draft_history_entry(**values)
    assert after == before and list(after) == list(before)
