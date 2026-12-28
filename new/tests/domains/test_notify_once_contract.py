"""알림은 한 번만 나간다: 되풀이해 불러도, 오래 묵었어도, 구독이 끊겼어도 지켜야 할 여섯 가지.

옛 코드에서 먼저 초록이어야 하고, 스위치를 켜도 그대로 초록이어야 한다.
"""

from __future__ import annotations

import datetime as dt
import sys
import types

import pytest

from db import db_session
from foms.services.datetime_kst import now_utc_naive
from models import DomainSideEffectOutbox, Notice, Notification, NotificationEvent, NotificationPushSubscription, NotificationUserState
from tests.support import alimtalk_paths, notice_board_paths, notify_paths
from tests.support.db_fixture import db  # noqa: F401
from tests.support.notify_same import PushError, PushService, notice, order, person, receiver
from tests.support.solapi_fixtures import solapi_env_lahom_only, stub_solapi_ok  # noqa: F401

PHONE = "https://push.example.test/phone"


@pytest.fixture
def push(monkeypatch):
    """휴대폰 알림을 켜고, 보내는 꾸러미를 가짜로 바꾼다."""
    service = PushService()
    monkeypatch.setitem(sys.modules, "pywebpush", types.SimpleNamespace(webpush=service, WebPushException=PushError))
    for name, value in (("FOMS_WEB_PUSH_ENABLED", "1"), ("VAPID_PRIVATE_KEY", "key"), ("VAPID_CLAIMS_SUB", "mailto:a@example.test")):
        monkeypatch.setenv(name, value)
    return service


def _urgent(minutes_ago: float = 0) -> Notification:
    """기기 한 대를 가진 직원이 받을 급한 알림. 만든 때를 진짜 지금에서 센다."""
    user = person("staff_a", "홍길동", team="CS")
    row = notice("URGENT_MENTION", is_urgent=True, target_user_id=user.id, created_at=now_utc_naive() - dt.timedelta(minutes=minutes_ago))
    receiver(row, user, "pending", PHONE)
    return row


def _queued(row: Notification, key: str) -> DomainSideEffectOutbox:
    made = NotificationEvent(notification_id=row.id, event_type="created")
    db_session.add(made)
    db_session.flush()
    job = DomainSideEffectOutbox(source_domain="NOTIFICATION_EVENT", notification_event_id=made.id, effect_type="NOTIFICATION",
                                 dedupe_key=key, provider_idempotency_key=key, payload={"notification_id": row.id})
    db_session.add(job)
    db_session.flush()
    return job


def test_same_notification_twice_is_sent_once(db, push):  # noqa: F811
    row = _urgent()
    for key in ("a", "b"):
        notify_paths.handle_notification_push(_queued(row, key))
    assert [call[0].count(PHONE) for call in push.calls] == [1]


@pytest.mark.parametrize("minutes_late, sent", [(-1, 1), (1, 0)])
def test_job_older_than_limit_is_dropped(db, push, minutes_late, sent):  # noqa: F811
    limit = notify_paths.QUEUED_PUSH_STALE_AFTER
    assert limit == dt.timedelta(minutes=30)
    row = _urgent(30 + minutes_late)
    result = notify_paths.send_push_for_notification(row.id, db=db, max_age=limit)
    assert len(push.calls) == sent
    assert (result.get("reason") == "stale") is (sent == 0)


@pytest.mark.parametrize("code, ended", [(410, True), (404, True), (500, False)])
def test_ended_subscription_is_not_used_again(db, push, code, ended):  # noqa: F811
    row = _urgent()
    push.answers[PHONE] = PushError(code)
    notify_paths.send_push_for_notification(row.id, db=db)
    phone = db.query(NotificationPushSubscription).one()
    db.refresh(phone)
    assert (phone.revoked_at is not None) is ended
    tried = len(push.calls)
    notify_paths.send_push_for_notification(row.id, db=db)
    assert (len(push.calls) == tried) is ended


def test_alimtalk_for_same_visit_is_queued_once(db, monkeypatch, solapi_env_lahom_only, stub_solapi_ok):  # noqa: F811
    monkeypatch.setenv("FOMS_ALIMTALK_AUTO_ENABLED", "1")
    row = order()
    row.status, row.is_erp_order = "ERPORDER", True
    row.structured_data = {
        "parties": {"customer": {"name": "홍길동", "phone": "010-0000-0000"}, "orderer": {"name": "라홈시스템"}},
        "schedule": {"measurement": {"date": "2026-08-14", "time": "3시 30분"}}, "items": [{"product_name": "붙박이장"}]}
    db.commit()
    order_id = row.id
    for _ in range(2):
        alimtalk_paths.maybe_send_measure_alimtalk(order_id)
    db.expire_all()
    jobs = db.query(DomainSideEffectOutbox).filter_by(effect_type="ALIMTALK_SEND").all()
    assert [job.dedupe_key for job in jobs] == [f"alimtalk:measure:{order_id}:2026-08-14:3시 30분"]
    assert stub_solapi_ok == []


def test_notice_is_claimed_once(db, monkeypatch):  # noqa: F811
    queued: list[int] = []
    monkeypatch.setattr(*notice_board_paths.patch_target("enqueue_push_for_notification"), lambda nid, **_: queued.append(nid))
    people = [person(name, name, team="CS") for name in ("staff_a", "staff_b")]
    row = Notice(title="공지", body="글", display_mode="POPUP", audience_staff_all=True, starts_at=now_utc_naive() - dt.timedelta(minutes=1),
                 created_by_user_id=people[0].id)
    db.add(row)
    db.commit()
    counts = [notice_board_paths.dispatch_notice_push(db, db.get(Notice, row.id), enqueue=True) for _ in range(2)]
    assert counts == [2, 0]
    assert notice_board_paths.sweep_due_notice_pushes(db)["notices"] == 0
    assert len(queued) == len(set(queued)) == 2


def test_each_reminder_step_runs_once(db):  # noqa: F811
    now = dt.datetime(2026, 7, 4, 12, 0)
    staff = person("staff_a", "홍길동", team="CS")
    person("boss_a", "김철수", role="MANAGER", team="CS")
    person("admin_a", "이영희", role="ADMIN")
    row = notice("URGENT_MENTION", is_urgent=True, target_user_id=staff.id)
    receiver(row, staff)
    state = db.query(NotificationUserState).one()
    state.created_at = now - dt.timedelta(minutes=6)
    db.flush()
    later = now + dt.timedelta(minutes=6)
    results = [notify_paths.escalate_overdue_urgent(db, now=when) for when in (now, now, later, later)]
    assert [result["escalated"] for result in results] == [1, 0, 0, 0]
    assert [result["operator_escalated"] for result in results] == [0, 0, 1, 0]
