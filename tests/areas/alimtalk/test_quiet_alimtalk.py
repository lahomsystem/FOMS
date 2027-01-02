"""시공일 안내 미리 보기와, 뒤에서 도는 일이 알림톡 한 건을 꺼내 보내는 갈래가 옛 코드와 새 코드에서 같은지 본다.

벤더로 나가는 곳은 양쪽 모두 가짜다.
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from db import db_session
from foms.areas.alimtalk.service import construction as new_construction
from foms.areas.alimtalk.service import outbox as new
from foms.services import alimtalk_delivery_handler as old
from foms.services import kakao_alimtalk_construction as old_construction
from models import Order

FULL = {"parties": {"customer": {"name": "  홍길동  "}, "orderer": {"name": "김철수"}},
        "schedule": {"construction": {"date": "2026-09-21|2026-09-20|2026-09-21", "time": "오후 2시"}}}
LONG = {"parties": {"customer": {"name": "가" * 300}, "orderer": {"name": "나" * 300}},
        "schedule": {"construction": {"date": "날짜 아님", "time": "다" * 50}}}


@pytest.mark.parametrize("sd", [
    None, {}, "글자", FULL, LONG,
    {"parties": {"customer": {"name": ""}, "orderer": {"name": 0}}, "schedule": {"construction": {"time": ""}}},
    {"parties": None, "schedule": {"construction": None}}])
def test_construction_preview(sd):
    before = old_construction.render_construction_preview(sd)
    assert new_construction.render_construction_preview(sd) == before
    assert "#{" not in before


def _run(home, monkeypatch, caplog, row, reply):
    sent = []

    def fake(session, order, **kwargs):
        sent.append((session is not None, order.customer_name, kwargs))
        return dict(reply)

    monkeypatch.setattr(home, "send_alimtalk_in_session", fake)
    caplog.clear()
    try:
        answer = home.handle_alimtalk_send(row)
    except Exception as error:
        answer = (type(error).__name__, str(error))
    logs = [(r.name, r.levelname, r.getMessage()) for r in caplog.records if r.name == "sidefx_alimtalk"]
    return answer, sent, logs


@pytest.fixture
def handle(app, monkeypatch, caplog):
    """주문 하나를 저장해 두고, 꺼낸 줄 하나를 옛 일과 새 일에 넘겨 답 · 보낸 것 · 로그를 견준다."""
    caplog.set_level("INFO", logger="sidefx_alimtalk")
    order = Order(received_date="2026-09-10", customer_name="홍길동", phone="010-0000-0000", address="서울",
                  product="가구", status="PRODUCTION", is_erp_order=True, structured_data={})
    db_session.add(order)
    db_session.commit()

    def both(payload="order", reply=None, attached=True):
        value = {"order_id": order.id} if payload == "order" else payload
        row = SimpleNamespace(id=7, payload=value, dedupe_key="열쇠", order_event_id=11)
        for home in (old, new):
            session = db_session() if attached else None
            monkeypatch.setattr(home.Session, "object_session", staticmethod(lambda _row: session))
        before, after = (_run(home, monkeypatch, caplog, row, reply or {}) for home in (old, new))
        assert after == before
        return before

    return both


def test_detached_row(handle):
    answer, sent, _ = handle(attached=False)
    assert answer == ("AlimtalkDeliveryError", "outbox row 7 is not attached to a session") and not sent


@pytest.mark.parametrize("payload", [None, {}, {"order_id": None}, {"order_id": "abc"}, {"order_id": 999999}])
def test_nothing_to_send(handle, payload):
    answer, sent, logs = handle(payload)
    assert answer is None and not sent and logs


def test_sent(handle):
    answer, sent, logs = handle(reply={"sent": True})
    assert answer is None and len(sent) == 1 and not logs
    assert sent[0][2] == {"dedupe_key": "열쇠", "event_id": 11}


@pytest.mark.parametrize("error", ["network", "server_error", "rate_limited", "disabled", "unknown", None])
def test_not_sent(handle, error):
    answer, sent, logs = handle(reply={"sent": False, "error": error})
    assert len(sent) == 1 and (answer is not None or logs)
