"""상담 새 글 알림이 받지 않을 글과 실패 앞에서 옛 코드와 똑같이 남기는지 본다."""

import logging

import pytest

from db import db_session
from foms.areas.notify.service import consult_alert, push_queue
from foms.services.notifications import haud_consult_alert, push_sender
from models import OrderEvent
from tests.support.notify_same import NOW, order, person, same

pytestmark = pytest.mark.usefixtures("app")
OUTSIDE = logging.getLogger("outside")
ENTITY = {"chatType": "userChat", "chatId": "uc-1", "personType": "user", "channelId": "ch-1",
          "personId": "u-1", "plainText": "설치 일정이 언제인가요?"}


def _note(name, answer=None):
    def call(*args, **options):
        OUTSIDE.info("%s %r", name, args)
        return answer
    return call


@pytest.fixture(autouse=True)
def _fixed(monkeypatch):
    for module in (push_sender, push_queue):
        monkeypatch.setattr(module, "enqueue_push_for_notification", _note("push", {"enqueued": True}))
    for module in (haud_consult_alert, consult_alert):
        monkeypatch.setattr(module, "has_app_context", lambda: True)
        monkeypatch.setattr(module, "emit_erp_notification_to_users", _note("screen"))


def _seed():
    """상담 담당 한 사람과, 상담 글이 이어진 지방 주문."""
    person("kim", team="CS")
    row = order()
    row.is_erp_order, row.status, row.is_regional = True, "RECEIVED", True
    row.structured_data = {"parties": {"customer": {"name": "홍길동"}, "orderer": {"name": "하우드"}}}
    db_session.add(OrderEvent(order_id=row.id, event_type="SHARE_CONSULT_DELIVERED",
                              payload={"user_chat_id": "uc-1", "status": "sent"}))


def _after(monkeypatch, body):
    return same(monkeypatch, _seed,
                lambda _s: haud_consult_alert.alert_after_user_chat(db_session, body, now=NOW),
                lambda _s: consult_alert.alert_after_user_chat(db_session, body, now=NOW))


@pytest.mark.parametrize("changed, sent", [
    ({}, 1),
    ({"personType": "manager"}, 0),
    ({"personType": "bot"}, 0),
    ({"chatType": "group"}, 0),
    ({"chatId": ""}, 0),
    ({"channelId": None}, 0),
    ({"plainText": "주문번호: 12 확인코드: AB2345"}, 0),
    ({"plainText": "주문번호: 12"}, 1),
    ({"plainText": None}, 1),
    ({"chatId": "uc-9"}, 0),
])
def test_which_messages_ring(monkeypatch, changed, sent):
    after = _after(monkeypatch, {"type": "message", "entity": {**ENTITY, **changed}})
    assert after["answer"] == sent


@pytest.mark.parametrize("body", [{}, {"entity": None}, {"entity": "글"}])
def test_bodies_without_a_message(monkeypatch, body):
    assert _after(monkeypatch, body)["answer"] == 0


def test_failure_while_building_is_swallowed(monkeypatch):
    def broken(*_args):
        raise RuntimeError("막힘")

    for module in (haud_consult_alert, consult_alert):
        monkeypatch.setattr(module, "_linked_order", broken)
    after = _after(monkeypatch, {"type": "message", "entity": ENTITY})
    assert after["answer"] == 0
    assert ("rollback",) in after["steps"] and ("commit",) not in after["steps"]
    assert any("build failed" in line[2] for line in after["logs"])
