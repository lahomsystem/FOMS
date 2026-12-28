"""나눈 휴대폰 알림 보내기가 옛 함수와 똑같이 보내고 똑같이 남기는지 본다."""

import datetime as dt

import pytest

from db import db_session
from foms.areas.notify.queries import push as new_reads
from foms.areas.notify.service import push_outbox, push_overlap, push_queue, push_send
from foms.services.jobs import queue as job_queue
from foms.services.notifications import notification_push_delivery, push_overlap as old_overlap, push_sender
from models import DomainSideEffectOutbox, NotificationEvent, NotificationPushSubscription
from tests.support.notify_same import NOW, PushError, notice, order, person, receiver, same

pytestmark = pytest.mark.usefixtures("app")
HALF_HOUR = dt.timedelta(minutes=30)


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
    monkeypatch.setenv("VAPID_PRIVATE_KEY", " key ")
    monkeypatch.delenv("VAPID_CLAIMS_SUB", raising=False)
    monkeypatch.delenv("FOMS_PUSH_P1_TYPES", raising=False)


def _send(monkeypatch, seed, answers=None, installed=True, **options):
    return same(
        monkeypatch, seed,
        lambda nid: push_sender.send_push_for_notification(nid, db=db_session, **options),
        lambda nid: push_send.send_push_for_notification(nid, db=db_session, **options),
        answers=answers, installed=installed,
    )


def _one(ntype="DRAWING_REVISION", status="pending", team="SALES", off=None, state=None, **values):
    """받는 사람 한 명, 기기 한 대."""
    def seed():
        user = person("kim", team=team, notification_off=off)
        notif = notice(ntype, order_id=order().id, **values)
        receiver(notif, user, status, "https://a/1", **(state or {}))
        return notif.id
    return seed


@pytest.mark.parametrize("seed, options, reason", [
    (lambda: 999, {}, "notification_not_found"),
    (_one("NOT_FOR_PHONES"), {}, "severity_skipped"),
    (_one(minutes_ago=31), {"max_age": HALF_HOUR}, "stale"),
    (_one("DRAWING_TRANSFERRED", title="도면 바로 반영 — 문"), {}, "list_only"),
    (_one("DRAWING_TRANSFERRED", facts={"kind": "drawing_hotfix"}), {}, "list_only"),
    (_one(team="CONSTRUCTION"), {}, "no_pending_states"),
    (_one(off=["drawing_revision"]), {}, "no_pending_states"),
    (_one(status="push_attempted"), {"skip_attempted": True}, "no_pending_states"),
    (_one(status="opened"), {}, "no_pending_states"),
])
def test_nothing_is_sent(monkeypatch, seed, options, reason):
    seen = _send(monkeypatch, seed, **options)
    assert seen["answer"] == {"sent": 0, "failed": 0, "revoked": 0, "reason": reason}
    assert seen["pushes"] == []


@pytest.mark.parametrize("seed, options", [
    (_one(), {}),
    (_one(minutes_ago=30), {"max_age": HALF_HOUR}),
    (_one(minutes_ago=99), {}),
    (_one(status="push_attempted"), {}),
    (_one(status="push_failed"), {"skip_attempted": True}),
    (_one(off=["foms_notice"]), {}),
    (_one("URGENT_MENTION", is_urgent=True), {}),
    (_one("INSTALLER_ASSIGNED", team="CONSTRUCTION"), {}),
    (_one("INSTALLER_ASSIGNED"), {}),
    (_one("FOMS_NOTICE"), {}),
    (_one("ERP_ACTION_PROPOSAL", message="시공일 바꾸기 · 주문 #1 · 제안 #2"), {}),
])
def test_one_device_gets_it(monkeypatch, seed, options):
    seen = _send(monkeypatch, seed, **options)
    assert seen["answer"] == {"sent": 1, "failed": 0, "revoked": 0, "reason": None}
    assert len(seen["pushes"]) == 1


def test_flag_and_package_missing(monkeypatch):
    assert _send(monkeypatch, _one(), installed=False)["answer"]["reason"] == "pywebpush_unavailable"
    for value in ("0", " ", "off"):
        monkeypatch.setenv("FOMS_WEB_PUSH_ENABLED", value)
        seen = _send(monkeypatch, _one())
        assert seen["answer"]["reason"] == "flag_off"
        assert seen["steps"] == []


def test_many_devices_with_mixed_answers(monkeypatch):
    def seed():
        first, second, third, fourth = (person(name, team="SALES") for name in ("a", "b", "c", "d"))
        notif = notice(order_id=order().id)
        receiver(notif, first, "pending", "https://a/ok", "https://a/gone", "https://a/broken")
        receiver(notif, second, "pending", "https://b/lost", "https://b/odd", "https://b/silent")
        receiver(notif, third)
        receiver(notif, fourth, "push_failed", "https://d/ok")
        receiver(notice("FOMS_NOTICE"), first)
        return notif.id

    seen = _send(monkeypatch, seed, answers={
        "https://a/gone": PushError(410), "https://a/broken": PushError(500), "https://b/lost": PushError(404),
        "https://b/odd": ValueError("이상한 답"), "https://b/silent": PushError(),
    })
    assert seen["answer"] == {"sent": 2, "failed": 5, "revoked": 2, "reason": None}
    assert {endpoint for endpoint, gone in seen["devices"] if gone == NOW} == {"https://a/gone", "https://b/lost"}
    assert [state[3] for state in seen["states"][:4]] == ["push_attempted", "push_failed", "pending", "push_attempted"]


def _overlapping(earlier_status="push_attempted", skipped_before=False):
    """같은 주문의 앞선 알림을 첫 사람만 받았고, 뒤 알림은 두 사람이 받는다."""
    def seed():
        first, second = person("a", team="SALES"), person("b", team="SALES")
        oid = order().id
        before = notice("REGIONAL_SHARE_ASK", minutes_ago=1, order_id=oid)
        receiver(before, first, earlier_status)
        notif = notice("DRAWING_TRANSFERRED", order_id=oid)
        receiver(notif, first, "pending", "https://a/1")
        receiver(notif, second, "pending", "https://b/1")
        if skipped_before:
            push_sender._drop_overlapped(db_session, notif, push_sender._pending_states(db_session, notif.id))
        return notif.id
    return seed


def test_same_story_rings_once(monkeypatch):
    seen = _send(monkeypatch, _overlapping())
    assert seen["answer"]["sent"] == 1
    assert [row[3] for row in seen["events"]].count("push_overlap_skipped") == 1
    again = _send(monkeypatch, _overlapping(skipped_before=True))
    assert [row[3] for row in again["events"]].count("push_overlap_skipped") == 1
    assert _send(monkeypatch, _overlapping(earlier_status="push_failed"))["answer"]["sent"] == 2


def test_everyone_already_heard(monkeypatch):
    def seed():
        user, oid = person("a", team="SALES"), order().id
        receiver(notice("REGIONAL_SHARE_ASK", order_id=oid), user, "push_attempted", "https://a/1")
        notif = notice("DRAWING_TRANSFERRED", order_id=oid)
        receiver(notif, user)
        return notif.id
    assert _send(monkeypatch, seed)["answer"]["reason"] == "overlapped"


@pytest.mark.parametrize("before, after, skipped", [
    ({}, {}, True),
    ({"minutes_ago": 2}, {}, True),
    ({"minutes_ago": 3}, {}, False),
    ({}, {"is_urgent": True}, False),
    ({}, {"order_id": None}, False),
    ({}, {"ntype": "FOMS_NOTICE"}, False),
    ({"ntype": "FOMS_NOTICE"}, {}, False),
    ({"ntype": "DRAWING_TRANSFERRED"}, {}, False),
    ({"ntype": "DRAWING_TRANSFERRED", "is_urgent": True}, {}, True),
    ({"ntype": "DRAWING_TRANSFERRED", "facts": {"kind": "drawing_hotfix"}}, {"ntype": "PRODUCTION_ORDER_CHANGED",
                                                                            "facts": {"kind": "drawing_resent"}}, False),
    ({"ntype": "DRAWING_TRANSFERRED"}, {"ntype": "PRODUCTION_ORDER_CHANGED", "facts": {"kind": "drawing_resent"}}, True),
    ({"status": "queue_unavailable"}, {}, False),
])
@pytest.mark.parametrize("asks_phone", [None, True, False])
def test_who_already_heard(monkeypatch, before, after, skipped, asks_phone):
    def seed():
        user, oid = person("a"), order().id
        first = {"ntype": "REGIONAL_SHARE_ASK", "order_id": oid, **before}
        status = first.pop("status", "pending")
        receiver(notice(**first), user, status)
        return notice(**{"ntype": "DRAWING_TRANSFERRED", "order_id": oid, **after}), user.id

    is_push = None if asks_phone is None else (lambda _type, _urgent: asks_phone)
    seen = same(
        monkeypatch, seed,
        lambda made: old_overlap.overlapped_users(db_session, made[0], [made[1], None, made[1]], is_push),
        lambda made: push_overlap.overlapped_users(db_session, made[0], [made[1], None, made[1]], is_push),
    )
    assert bool(seen["answer"]) is (skipped and asks_phone is not False)


def test_own_session_commits_or_rolls_back(monkeypatch):
    def pair(seed):
        return same(monkeypatch, seed, push_sender.send_push_for_notification, push_send.send_push_for_notification)

    assert [step[0] for step in pair(_one())["steps"] if step[0] != "sql"] == ["commit", "remove"]
    broken = pair(lambda: "번호 아님")
    assert broken["answer"][0] == "ValueError"
    for module in (push_sender, push_send):
        monkeypatch.setattr(module, "_urgency", lambda _notif: 1 / 0)
    assert [step[0] for step in pair(_one())["steps"] if step[0] != "sql"] == ["rollback", "remove"]


@pytest.mark.parametrize("answer, reason", [
    (None, None), (PushError(410), "subscription_expired"), (PushError(404), "subscription_expired"),
    (PushError(500), "push_failed"), (PushError(), "push_failed"), (ValueError("이상한 답"), "push_failed"),
])
@pytest.mark.parametrize("own", [True, False])
def test_test_push(app, monkeypatch, answer, reason, own):
    def seed():
        receiver(notice(), person("a"), "pending", "https://a/1")
        return db_session.query(NotificationPushSubscription.id).scalar()

    db = None if own else db_session
    with app.app_context():
        seen = same(monkeypatch, seed, lambda sid: push_sender.send_test_push(sid, db),
                    lambda sid: push_send.send_test_push(sid, db), answers={"https://a/1": answer})
    assert seen["answer"]["reason"] == reason
    assert (("commit",) in seen["steps"]) is (own and reason == "subscription_expired")


def test_test_push_cannot_start(monkeypatch):
    def pair(**options):
        return same(monkeypatch, lambda: 1, lambda sid: push_sender.send_test_push(sid, db_session),
                    lambda sid: push_send.send_test_push(sid, db_session), **options)["answer"]["reason"]
    assert pair() == "no_active_subscription"
    assert pair(installed=False) == "pywebpush_unavailable"
    monkeypatch.setenv("VAPID_PRIVATE_KEY", "  ")
    assert pair() == "vapid_not_configured"


@pytest.mark.parametrize("value", [None, "", "  ", " 1 ", "TRUE", "On", "no", "mailto:a@example.com "])
def test_settings_read_the_same(monkeypatch, value):
    for name in ("FOMS_WEB_PUSH_ENABLED", "VAPID_PRIVATE_KEY", "VAPID_CLAIMS_SUB"):
        monkeypatch.delenv(name, raising=False)
        if value is not None:
            monkeypatch.setenv(name, value)
    assert push_queue._web_push_enabled() == push_sender._web_push_enabled()
    assert push_send._vapid_private_key() == push_sender._vapid_private_key()
    assert push_send._vapid_claims_sub() == push_sender._vapid_claims_sub()


class _Queue:
    def __init__(self, seen, broken):
        self.seen, self.broken = seen, broken

    def enqueue(self, *args, **options):
        self.seen.append((args, options))
        if self.broken:
            raise RuntimeError("줄이 끊겼다")


@pytest.mark.parametrize("has_queue, status, broken, reason", [
    (True, {"state": "reachable", "worker_count": 1}, False, None),
    (True, {"worker_count": 1}, False, None),
    (True, {"state": "reachable", "worker_count": 0}, False, "waiting_for_worker"),
    (True, {"state": "reachable", "worker_count": None, "worker_count_known": False}, False, None),
    (True, {"state": "reachable", "worker_count": 1}, True, "queue_unavailable"),
    (True, {"state": "unreachable"}, False, "queue_unavailable"),
    (True, {"state": "disabled"}, False, "queue_unavailable"),
    (False, {}, False, "queue_unavailable"),
])
def test_waiting_line(app, monkeypatch, has_queue, status, broken, reason):
    asked = []
    monkeypatch.setattr(job_queue, "get_rq_queue", lambda: _Queue(asked, broken) if has_queue else None)
    monkeypatch.setattr(job_queue, "get_rq_runtime_status", lambda: status)
    with app.app_context():
        seen = same(monkeypatch, _one(), push_sender.enqueue_push_for_notification,
                    push_queue.enqueue_push_for_notification)
        assert seen["answer"] == {"enqueued": reason != "queue_unavailable", "reason": reason}
        assert (("commit",) in seen["steps"]) is (reason == "queue_unavailable")
        assert asked[: len(asked) // 2] == asked[len(asked) // 2:]
        assert {call[0][0] for call in asked} <= {"foms.services.jobs.tasks.send_push_for_notification_task"}
        monkeypatch.setenv("FOMS_WEB_PUSH_ENABLED", "")
        off = same(monkeypatch, _one(), push_sender.enqueue_push_for_notification,
                   push_queue.enqueue_push_for_notification)
    assert off["answer"] == {"enqueued": False, "reason": "flag_off"}


@pytest.mark.parametrize("payload, minutes_ago, pushes", [
    ("mine", 29, 1), ("mine", 31, 0), ({"notification_id": 999}, 0, 0), ({"notification_id": True}, 0, 0),
    ({"notification_id": "글"}, 0, 0), ([], 0, 0),
])
def test_background_job(monkeypatch, payload, minutes_ago, pushes):
    monkeypatch.setenv("VAPID_PRIVATE_KEY", " ")

    def seed():
        nid = _one(minutes_ago=minutes_ago)()
        made = NotificationEvent(notification_id=nid, event_type="created")
        db_session.add(made)
        db_session.flush()
        row = DomainSideEffectOutbox(source_domain="NOTIFICATION_EVENT", notification_event_id=made.id,
                                     effect_type="NOTIFICATION",
                                     payload={"notification_id": nid} if payload == "mine" else payload)
        db_session.add(row)
        return row

    seen = same(monkeypatch, seed, notification_push_delivery.handle_notification_push,
                push_outbox.handle_notification_push)
    assert len(seen["pushes"]) == pushes
    assert "VAPID_PRIVATE_KEY, VAPID_CLAIMS_SUB" in seen["logs"][0][2]
