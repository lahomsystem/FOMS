"""나간 채널을 한 번 물어 이력에 굳히는 일이 옛 코드와 새 코드에서 같은지 본다."""

from __future__ import annotations

import copy
import datetime

import pytest
from sqlalchemy import event

from db import db_session, engine
from foms.areas.alimtalk.service import channel as new
from foms.areas.alimtalk.service import provider as new_provider
from foms.services import kakao_alimtalk as old
from models import Order
from tests.support.db_fixture import db  # noqa: F401 — 시험이 이름으로 받는 준비물
from tests.support.solapi_fixtures import solapi_env  # noqa: F401 — 시험이 이름으로 받는 준비물

NOW = datetime.datetime(2026, 8, 14, 3, 0, 0)
SENT = {"sent_at": (NOW - datetime.timedelta(seconds=120)).isoformat(), "message_id": "M1", "error": None, "channel": None,
        "channel_checked_at": None, "dedupe_key": "k"}
KEYS = ("SOLAPI_API_KEY", "SOLAPI_SENDER_PHONE")


def _ago(seconds: float) -> str:
    return (NOW - datetime.timedelta(seconds=seconds)).isoformat()


#: 이력과, 그 이력을 보고 벤더에 물어야 하는지.
HISTORIES = [
    (SENT, True), (None, False), ("글", False), ({}, False),
    ({**SENT, "error": "network"}, False), ({**SENT, "error": ""}, False), ({**SENT, "message_id": ""}, False),
    ({**SENT, "channel": "ATA", "channel_checked_at": "2026-08-14T02:59:00"}, False),
    ({**SENT, "channel_checked_at": "2026-08-14T02:59:00", "sent_at": _ago(1)}, False),
    ({**SENT, "sent_at": _ago(59)}, False), ({**SENT, "sent_at": _ago(60)}, True),
    ({**SENT, "sent_at": None}, True), ({**SENT, "sent_at": "글"}, True), ({**SENT, "message_id": 55}, True),
]


@pytest.fixture
def ask(db, solapi_env, monkeypatch, caplog):  # noqa: F811 — 불러온 준비물을 이름으로 받는다
    """같은 주문을 옛 코드와 새 코드에 차례로 묻고 답 · 저장된 값 · 기록 · 오간 SQL 을 돌려준다."""
    caplog.set_level("INFO", logger="foms.services.kakao_alimtalk")
    for home in (old, new):
        monkeypatch.setattr(home, "now_utc_naive", lambda: NOW)

    def run(confirm, history, reply, meanwhile):
        order = Order(received_date=NOW.date(), customer_name="홍길동", phone="", address="서울", product="가구", status="RECEIVED",
                      is_erp_order=True, structured_data={"parties": {"orderer": {"name": "라홈"}}, "alimtalk_measurement": copy.deepcopy(history)})
        db_session.add(order)
        db_session.commit()
        number, asked, said = order.id, [], []

        def fake(message_id):
            asked.append(message_id)
            if meanwhile is not None:
                other = db_session.get(Order, number)
                other.structured_data = meanwhile
                db_session.commit()
            if isinstance(reply, Exception):
                raise reply
            return reply

        for home in (old, new):
            monkeypatch.setattr(home, "_solapi_lookup_channel", fake)
        caplog.clear()

        def note(conn, cursor, statement, *rest):
            said.append(statement)

        event.listen(engine, "before_cursor_execute", note)
        try:
            answer = confirm(number)
        finally:
            event.remove(engine, "before_cursor_execute", note)
        db_session.expire_all()
        saved = db_session.get(Order, number).structured_data
        logs = [(r.levelname, r.getMessage().replace(f"order_id={number}", "order_id=N")) for r in caplog.records]
        return answer, saved, asked, logs, said

    def both(history, reply="SMS", meanwhile=None):
        before, after = (run(confirm, history, reply, meanwhile) for confirm in (old.confirm_channel, new.confirm_channel))
        assert after == before
        return after

    return both


@pytest.mark.parametrize("history, is_asked", HISTORIES)
def test_histories_same(ask, history, is_asked):
    assert bool(ask(history)[2]) is is_asked


@pytest.mark.parametrize("reply", ["ATA", "LMS", None, TimeoutError("늦음"), ValueError("invalid phone"), RuntimeError("모름")])
def test_vendor_answers_same(ask, reply):
    answer, saved, _, logs, _ = ask(SENT, reply)
    assert answer["checked"] is not isinstance(reply, Exception) and logs
    assert bool(saved["alimtalk_measurement"]["channel_checked_at"]) is answer["checked"]


@pytest.mark.parametrize("meanwhile", [
    {"메모": "그 사이 저장"}, {"메모": "글", "alimtalk_measurement": "글"}, {"alimtalk_measurement": {**SENT, "message_id": "M2"}}])
def test_saved_meanwhile_same(ask, meanwhile):
    """벤더에 묻는 동안 다른 사람이 저장한 값을 덮지 않는다."""
    saved = ask(SENT, "SMS", meanwhile)[1]
    assert saved.get("메모") == meanwhile.get("메모") and saved["alimtalk_measurement"]["channel"] == "SMS"


def test_not_configured_and_no_order_same(ask, monkeypatch):
    for name in KEYS:
        monkeypatch.delenv(name)
    assert ask(SENT)[0]["error"] == "not_configured"
    assert new.confirm_channel(987654) == old.confirm_channel(987654)
    assert new_provider.is_configured("LAHOM") is False


@pytest.mark.parametrize("home", [old, new])
def test_session_is_closed(db, monkeypatch, home):  # noqa: F811 — 불러온 준비물을 이름으로 받는다
    """없는 주문이어도 빌린 세션을 돌려준다."""
    borrowed, closed = home._session_factory(), []
    give_back = borrowed.close
    monkeypatch.setattr(borrowed, "close", lambda: closed.append(True) or give_back())
    monkeypatch.setattr(home, "_session_factory", lambda: borrowed)
    assert home.confirm_channel(987654)["error"] == "order_not_found"
    assert closed == [True]
