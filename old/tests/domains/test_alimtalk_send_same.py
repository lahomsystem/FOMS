"""주문 한 건의 알림톡을 보내고 이력을 남기는 일이 옛 코드와 새 코드에서 같은지 본다."""

from __future__ import annotations

import copy
import datetime
import logging
from types import SimpleNamespace

import pytest

from db import db_session
from foms.areas.alimtalk.service import send as new
from foms.services import kakao_alimtalk as old
from foms.services.auth.partner_scope import PARTNER_SOURCE_MARKER
from models import DomainSideEffectOutbox, Order, OrderEvent, User
from tests.support.db_fixture import db  # noqa: F401 — 시험이 이름으로 받는 준비물
from tests.support.solapi_fixtures import solapi_env_lahom_only as solapi_env  # noqa: F401 — 시험이 이름으로 받는 준비물

DAY = datetime.datetime(2026, 8, 13, 9, 0)
SD = {
    "parties": {"customer": {"name": "홍길동", "phone": "010-0000-1234"}, "orderer": {"name": "라홈"}},
    "schedule": {"measurement": {"date": "2026-08-14", "time": "3시 30분"}},
    "items": [{"product_name": "여닫이"}],
}


def _with(**more) -> dict:
    return {**copy.deepcopy(SD), **more}


#: 주문의 모습과, 저절로 보내는 길이 자리를 맡는지.
ORDERS = {
    "보낼 수 있음": ({}, SD, True),
    "지운 주문": ({"status": "DELETED"}, SD, False),
    "지운 때만 있음": ({"deleted_at": DAY}, SD, False),
    "임시 저장": ({"status": "DRAFT"}, SD, False),
    "임시 저장 표시": ({}, _with(meta={"draft": True}), False),
    "협력사 표시": ({}, _with(source=PARTNER_SOURCE_MARKER), False),
    "협력사 주문": ({"partner_org_id": 1}, SD, False),
    "일정 없음": ({}, _with(schedule={}), False),
    "번호 틀림": ({}, _with(parties={"customer": {"phone": "12"}, "orderer": {"name": "라홈"}}), False),
    "설정 없는 브랜드": ({}, _with(parties={"customer": {"phone": "010-0000-1234"}, "orderer": {"name": "하우드"}}), None),
    "빈 값": ({}, None, False),
}


@pytest.fixture
def world(db, solapi_env, monkeypatch, caplog):  # noqa: F811 — 불러온 준비물을 이름으로 받는다
    """같은 주문을 옛 코드와 새 코드에 차례로 맡기고, 답 · 나간 것 · 남은 것 · 기록을 돌려준다."""
    caplog.set_level(logging.INFO, logger="foms.services.kakao_alimtalk")
    monkeypatch.setenv("FOMS_ALIMTALK_AUTO_ENABLED", "1")
    db_session.add(User(username="sender", password="x", name="이영희", role="STAFF"))
    db_session.commit()

    def run(home, work, columns, sd, reply):
        order = Order(received_date=DAY.date(), customer_name="홍길동", phone="010-0000-1234", address="서울", product="가구",
                      is_erp_order=True, structured_data=copy.deepcopy(sd), **{"status": "ERPORDER", **columns})
        db_session.add(order)
        db_session.commit()
        number, sent = order.id, []

        def vendor(**message):
            sent.append(message)
            if isinstance(reply, Exception):
                raise reply
            return reply

        steps = []

        def opened(real=home._session_factory):
            """새로 연 DB 창구가 저장 · 되돌리기 · 닫기를 한 차례를 적는다."""
            session = real()
            for name in ("commit", "rollback", "close"):
                def told(name=name, act=getattr(session, name)):
                    steps.append(name)
                    return act()

                setattr(session, name, told)
            return session

        monkeypatch.setattr(home, "_solapi_send", vendor)
        monkeypatch.setattr(home, "_session_factory", opened)
        caplog.clear()
        first = work(home, number)
        db_session.expire_all()
        anchors = db_session.query(OrderEvent).filter_by(order_id=number).order_by(OrderEvent.id).all()
        rows = db_session.query(DomainSideEffectOutbox).filter(DomainSideEffectOutbox.order_event_id.in_([one.id for one in anchors])).all()
        history = dict((db_session.get(Order, number).structured_data or {}).get("alimtalk_measurement") or {})
        history.pop("sent_at", None)
        events = [(one.event_type, {k: v for k, v in (one.payload or {}).items() if k != "sent_at"}, one.created_by_user_id) for one in anchors]
        outbox = [(row.effect_type, row.source_domain, row.payload, row.dedupe_key, row.provider_idempotency_key) for row in rows]
        logs = [(record.levelname, record.getMessage()) for record in caplog.records]
        said = repr((first, history, events, outbox, logs, steps))
        for mark in ("order_id={}", "'order_id': {}", ":{}:"):
            said = said.replace(mark.format(number), mark.format("N"))
        return SimpleNamespace(answer=first, sent=sent, history=history, events=events, outbox=outbox, said=said, steps=steps)

    def both(work, columns=None, sd=SD, reply="M1"):
        before, after = (run(home, work, columns or {}, sd, reply) for home in (old, new))
        assert (after.sent, after.said) == (before.sent, before.said)
        return after

    return both


@pytest.mark.parametrize("name", ORDERS)
@pytest.mark.parametrize("more", [{}, {"manual_by": 1}, {"dedupe_key": "손으로 적은 열쇠"}, {"manual_by": 1, "dedupe_key": "열쇠"}])
def test_one_order_same(world, name, more):
    columns, sd, able = ORDERS[name]
    got = world(lambda home, number: home.send_alimtalk(number, **more), columns, sd)
    assert able is None or got.answer["sent"] is able
    assert bool(got.sent) is got.answer["sent"]


@pytest.mark.parametrize("name", ORDERS)
def test_reserving_same(world, name):
    columns, sd, able = ORDERS[name]
    got = world(lambda home, number: home.maybe_send_measure_alimtalk(number), columns, sd)
    assert not got.sent
    assert able is None or bool(got.outbox) is able


@pytest.mark.parametrize("reply", [None, TimeoutError("늦음"), ValueError("invalid phone"), RuntimeError("모름")])
def test_vendor_answers_same(world, reply):
    got = world(lambda home, number: home.send_alimtalk(number), reply=reply)
    assert got.answer["sent"] is not isinstance(reply, Exception) and len(got.sent) == 1


def test_sending_twice_same(world):
    """같은 열쇠로는 한 번만 보낸다."""
    got = world(lambda home, number: [home.send_alimtalk(number) for _ in range(2)])
    assert len(got.sent) == 1 and got.answer[0] == got.answer[1] == {"sent": True, "error": None}


@pytest.mark.parametrize("more, count", [({}, 0), ({"manual_by": 1, "dedupe_key": "새 열쇠"}, 1)])
def test_sent_from_draft_same(world, more, count):
    """초안에서 이미 보낸 일정은 저절로 또 보내지 않지만, 사람이 누르면 보낸다."""
    history = {"message_id": "M0", "error": None, "dedupe_key": "초안", "draft_schedule": old.build_draft_schedule_signature(SD)}
    got = world(lambda home, number: home.send_alimtalk(number, **more), sd=_with(alimtalk_measurement=history))
    assert len(got.sent) == count and got.answer["sent"]


def test_reserving_twice_same(world):
    got = world(lambda home, number: [home.maybe_send_measure_alimtalk(number) for _ in range(2)])
    assert len(got.outbox) == 1 and got.steps == ["commit", "close", "rollback", "close"]


def test_reserved_then_sent_same(world):
    """자리를 맡은 기록이 보낸 기록으로 바뀐다. 새 줄이 더 생기지 않는다."""
    def work(home, number):
        event_id = home._reserve_dedupe(number)[1]
        return home.send_alimtalk(number, event_id=event_id)

    got = world(work)
    assert [kind for kind, _, _ in got.events] == ["ALIMTALK_SENT"]


@pytest.mark.parametrize("off", ["FOMS_ALIMTALK_AUTO_ENABLED", "SOLAPI_API_KEY"])
def test_switched_off_same(world, monkeypatch, off):
    monkeypatch.delenv(off)
    assert not world(lambda home, number: home.maybe_send_measure_alimtalk(number)).outbox


def test_missing_order_same(world):
    got = world(lambda home, number: (home.send_alimtalk(987654), home.maybe_send_measure_alimtalk(987654)))
    assert got.answer[0] == {"sent": False, "error": "order_not_found"} and not got.sent


@pytest.mark.parametrize("name", ORDERS)
def test_draft_same(world, name):
    sd = ORDERS[name][1] or {}
    got = world(lambda home, number: home.send_alimtalk_for_sd(copy.deepcopy(sd), sent_by=1, dedupe_key="초안"))
    assert bool(got.sent) is got.answer["sent"] and not got.events
