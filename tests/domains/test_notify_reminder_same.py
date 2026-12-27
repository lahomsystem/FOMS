"""나눈 초안 되새김이 옛 함수와 똑같이 알리고 똑같이 남기는지 본다."""

import datetime as dt

import pytest

from db import db_session
from foms.areas.notify.service import draft_reminder
from foms.services.notifications import draft_send_reminder
from foms.services.order_draft_service import SEND_KIND_ALIMTALK, SEND_KIND_CHANNEL_MEASURE
from models import OrderDraft
from tests.support.notify_same import NOW, order, person, same

pytestmark = pytest.mark.usefixtures("app")


def _ago(minutes):
    return NOW - dt.timedelta(minutes=minutes)


def _sent(minutes_ago, kind=SEND_KIND_ALIMTALK, **more):
    return {kind: {"message_id": "m1", "sent_at": _ago(minutes_ago).isoformat(), **more}}


def _draft(user, key="d1", history=None, idle=0, data=None):
    """등록하지 않은 초안. `idle` 은 마지막으로 저장하고 흐른 분이다."""
    data = {"customer_name": "홍길동", "phone": "010-1111-2222"} if data is None else data
    db_session.add(OrderDraft(user_id=user.id, draft_key=key, step=1, payload={"data": data}, send_history=history,
                              created_at=_ago(idle), updated_at=_ago(idle), expires_at=NOW + dt.timedelta(days=7)))
    db_session.flush()


def _with_marks(name, call):
    """답과 함께 초안에 남은 표시도 견준다. 같은 자리에서 한 번 더 불러 되풀이하지 않는지도 본다."""
    def twice(_seeded):
        first, second = (getattr(call, name)(db_session, now=NOW) for _ in range(2))
        db_session.expire_all()
        marks = [row.send_history for row in db_session.query(OrderDraft).order_by(OrderDraft.id)]
        return first, second, marks
    return twice


def _drafts(monkeypatch, name, seed):
    return same(monkeypatch, seed, _with_marks(name, draft_send_reminder), _with_marks(name, draft_reminder))["answer"]


def _sent_draft(history, admins=2):
    def seed():
        owner = person("kim", name="김철수")
        for number in range(admins):
            person(f"boss{number}", role="ADMIN")
        _draft(owner, history=history)
    return seed


def _reminded(sent_ago, **marks):
    return {"draft_send_reminder": {**marks, "for_sent_at": _ago(sent_ago).isoformat()}}


@pytest.mark.parametrize("history, owner, admin", [
    (_sent(29), 0, 0),
    (_sent(30), 1, 0),
    (_sent(119, SEND_KIND_CHANNEL_MEASURE), 1, 0),
    (_sent(120), 1, 1),
    (_sent(200, error="실패"), 0, 0),
    ({SEND_KIND_ALIMTALK: {"message_id": "m1", "sent_at": "모름"}}, 0, 0),
    ({**_sent(200), **_sent(10, SEND_KIND_CHANNEL_MEASURE)}, 0, 0),
    ({**_sent(130), **_reminded(130, owner_at="전에")}, 0, 1),
    ({**_sent(130), **_reminded(130, owner_at="전에", admin_at="전에")}, 0, 0),
    ({**_sent(130), **_reminded(300, owner_at="전에", admin_at="전에")}, 1, 1),
    ({**_sent(130), "draft_send_reminder": "깨진 값"}, 1, 1),
])
def test_sent_but_not_registered(monkeypatch, history, owner, admin):
    first, second, _marks = _drafts(monkeypatch, "remind_unregistered_sent_drafts", _sent_draft(history))
    assert (first["checked"], first["owner_reminded"], first["admin_reminded"]) == (1, owner, admin)
    assert len(first["created_notification_ids"]) == owner + 2 * admin
    assert (second["owner_reminded"], second["admin_reminded"]) == (0, 0)


def test_sent_drafts_without_admins_or_with_many(monkeypatch):
    first, second, marks = _drafts(monkeypatch, "remind_unregistered_sent_drafts", _sent_draft(_sent(120), admins=0))
    assert (first["admin_reminded"], len(first["created_notification_ids"]), second["admin_reminded"]) == (1, 1, 0)
    assert marks[0]["draft_send_reminder"]["admin_at"] == NOW.isoformat()

    def seed():
        owner = person("kim", name="김철수")
        person("boss", role="ADMIN")
        for number, history in enumerate((_sent(500), _sent(40), _sent(150), None)):
            _draft(owner, f"d{number}", history, data={"customer_name": ["이영희", "", " 홍길동 ", "x"][number]})

    first, _second, _marks = _drafts(monkeypatch, "remind_unregistered_sent_drafts", seed)
    assert (first["checked"], first["owner_reminded"], first["admin_reminded"]) == (3, 3, 2)
    assert len(first["recipient_user_ids"]) == 2


@pytest.mark.parametrize("draft, told", [
    ({"idle": 59}, 0),
    ({"idle": 60}, 1),
    ({"idle": 24 * 60}, 1),
    ({"idle": 24 * 60 + 1}, 0),
    ({"idle": 90, "history": _sent(90)}, 0),
    ({"idle": 90, "history": {"draft_idle_reminder": {"for_updated_at": _ago(90).isoformat()}}}, 0),
    ({"idle": 90, "history": {"draft_idle_reminder": {"for_updated_at": _ago(91).isoformat()}}}, 1),
    ({"idle": 90, "history": {"draft_idle_reminder": "깨진 값"}}, 1),
    ({"idle": 90, "data": {"customer_name": " ", "phone": "010-1111-2222"}}, 0),
    ({"idle": 90, "data": {"customer_name": "홍길동", "phone": "없음"}}, 0),
    ({"idle": 90, "data": {"customer_name": "홍길동", "phone": "010-0000-0000"}}, 0),
])
def test_left_without_registering(monkeypatch, draft, told):
    def seed():
        order().created_at = NOW
        _draft(person("kim"), **draft)

    first, second, _marks = _drafts(monkeypatch, "remind_idle_unsent_drafts", seed)
    assert (first["owner_reminded"], len(first["recipient_user_ids"])) == (told, told)
    assert second["owner_reminded"] == 0

