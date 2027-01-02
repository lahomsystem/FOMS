"""휴대폰 알림의 종류별 글과 보내기 곁길이 옛 코드와 똑같은지 본다."""

import datetime as dt

import pytest

from db import db_session
from foms.areas.notify.queries import push as new_reads
from foms.areas.notify.schemas import push_text as new_text
from foms.areas.notify.service import push_outbox, push_send
from foms.services.notifications import notification_push_delivery, push_sender
from foms.services.notifications import push_text as old_text
from models import DomainSideEffectOutbox, NotificationEvent
from tests.support.notify_same import NOW, notice, order, person, receiver, same

pytestmark = pytest.mark.usefixtures("app")
TYPES = [
    "URGENT_MENTION", "NAVER_ORDER_CLAIMED", "NAVER_APP_EXPIRY", "ANNOUNCEMENT", "URGENT_ANNOUNCEMENT",
    "DRAWING_REVISION", "DRAWING_TRANSFERRED", "DRAWING_FILE_REMOVED", "PRODUCTION_ORDER_CHANGED",
    "HAUD_CONSULT_MESSAGE", "URGENT_ESCALATION", "SHIPMENT_CHANGED", "NOT_KNOWN", "",
]


@pytest.fixture(autouse=True)
def _fixed(monkeypatch):
    for module in (push_sender, push_send):
        monkeypatch.setattr(module, "_now", lambda: NOW)
    for module in (notification_push_delivery, push_outbox):
        monkeypatch.setattr(module, "now_utc_naive", lambda: NOW)
        monkeypatch.setattr(module, "_ENV_WARNED", False)
    for module in (push_sender, new_reads):
        monkeypatch.setattr(module, "get_today_kst", lambda: dt.date(2026, 3, 2))
    monkeypatch.setenv("FOMS_WEB_PUSH_ENABLED", "1")
    monkeypatch.setenv("VAPID_PRIVATE_KEY", "key")
    monkeypatch.delenv("VAPID_CLAIMS_SUB", raising=False)
    monkeypatch.delenv("FOMS_PUSH_P1_TYPES", raising=False)


@pytest.mark.parametrize("urgent", [False, True])
@pytest.mark.parametrize("ntype", TYPES)
def test_words_for_a_kind_alone(urgent, ntype):
    assert new_text.generic_title(urgent, ntype) == old_text.generic_title(urgent, ntype)
    assert new_text.generic_body(urgent, ntype) == old_text.generic_body(urgent, ntype)


def _changes(titles):
    """같은 주문의 생산 변경 알림이 잇달아 생긴 뒤 마지막 것을 보낼 차례."""
    def seed():
        user = person("kim", team="PRODUCTION")
        row = order()
        made = [notice("PRODUCTION_ORDER_CHANGED", minutes_ago=len(titles) - 1 - index, order_id=row.id,
                       target_team="PRODUCTION", title=title) for index, title in enumerate(titles)]
        for notif in made:
            receiver(notif, user, "pending", *([] if notif is not made[-1] else ["https://a/1"]))
        return made[-1].id
    return seed


@pytest.mark.parametrize("titles", [["시공일 바뀜"], ["주소 바뀜", "시공일 바뀜"]])
def test_production_changes_are_read_together(monkeypatch, titles):
    seen = same(monkeypatch, _changes(titles),
                lambda nid: push_sender.send_push_for_notification(nid, db=db_session),
                lambda nid: push_send.send_push_for_notification(nid, db=db_session))
    assert len(seen["pushes"]) == 1


def _job():
    """보낼 알림 한 건이 적힌 뒷일 줄."""
    user = person("kim", team="SALES")
    notif = notice("DRAWING_REVISION", order_id=order().id)
    receiver(notif, user, "pending", "https://a/1")
    made = NotificationEvent(notification_id=notif.id, event_type="created")
    db_session.add(made)
    db_session.flush()
    row = DomainSideEffectOutbox(source_domain="NOTIFICATION_EVENT", notification_event_id=made.id,
                                 effect_type="NOTIFICATION", payload={"notification_id": notif.id})
    db_session.add(row)
    return row


@pytest.mark.parametrize("flag, installed, reason", [("", True, "flag_off"), ("1", False, "pywebpush_unavailable")])
def test_job_that_can_never_send_says_so_loudly(monkeypatch, flag, installed, reason):
    monkeypatch.setenv("FOMS_WEB_PUSH_ENABLED", flag)
    seen = same(monkeypatch, _job, notification_push_delivery.handle_notification_push,
                push_outbox.handle_notification_push, installed=installed)
    assert not seen["pushes"]
    assert [line[1] for line in seen["logs"] if reason in line[2] and "발송 불가" in line[2]] == ["ERROR"]
