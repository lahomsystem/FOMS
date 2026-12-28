"""나눈 긴급 알림 재촉이 옛 함수와 똑같이 알리고 똑같이 남기는지 본다."""

import datetime as dt

import pytest

from db import db_session
from foms.api import notifications as badge_api
from foms.areas.notify.service import escalation
from foms.services.notifications import escalation as old_escalation, push_sender, realtime_notifications
from models import Notification, NotificationUserState
from tests.support.notify_same import NOW, notice, order, person, receiver, same

pytestmark = pytest.mark.usefixtures("app")


@pytest.fixture(autouse=True)
def _fixed(monkeypatch):
    for name in ("FOMS_ESCALATION_MINUTES", "FOMS_ESCALATION_EXEMPT_TYPES"):
        monkeypatch.delenv(name, raising=False)
    for module in (old_escalation, escalation):
        monkeypatch.setattr(module, "now_utc_naive", lambda: NOW)


def _later(minutes):
    return NOW + dt.timedelta(minutes=minutes)


def _urgent(managers=1, admins=1, notices=1, owners=1, ntype="URGENT_MENTION", **state):
    """영업팀 사람들이 6분째 확인하지 않은 급한 알림."""
    def seed():
        users = [person(f"kim{number}", team="SALES", name="김철수") for number in range(owners)]
        for number in range(managers):
            person(f"lee{number}", team="SALES", role="MANAGER", name="이영희")
        for number in range(admins):
            person(f"boss{number}", role="ADMIN")
        for _ in range(notices):
            notif = notice(ntype, is_urgent=True, order_id=order().id, message="긴 글 " * 60)
            for user in users:
                receiver(notif, user, **{"created_at": _later(-6), **state})
    return seed


def _sweeps(module, *times):
    """때마다 한 바퀴씩 돌고, 답과 함께 만든 알림과 단계를 올린 때를 준다."""
    def call(_seeded):
        answers = [module.escalate_overdue_urgent(db_session, now=now) for now in times]
        db_session.expire_all()
        notes = [(n.target_user_id, n.title, n.message, n.facts, n.is_urgent, n.created_at)
                 for n in db_session.query(Notification).order_by(Notification.id)]
        raised = [state.escalated_at for state in db_session.query(NotificationUserState).order_by(NotificationUserState.id)]
        return answers, notes, raised
    return call


def _counts(monkeypatch, seed, *times):
    answers = same(monkeypatch, seed, _sweeps(old_escalation, *times), _sweeps(escalation, *times))["answer"][0]
    return [(a["escalated"], a["operator_escalated"], a["checked"], len(a["created_notification_ids"])) for a in answers]


def test_each_stage_once(monkeypatch):
    times = [_later(minutes) for minutes in (-2, -1, 0, 5, 6, 30)]
    assert _counts(monkeypatch, _urgent(), *times) == [
        (0, 0, 1, 0), (0, 0, 1, 0), (1, 0, 1, 1), (0, 0, 1, 0), (0, 1, 1, 1), (0, 0, 1, 0)]
    assert _counts(monkeypatch, _urgent(), None) == [(1, 0, 1, 1)]


@pytest.mark.parametrize("people, stages", [
    ({"managers": 0}, [(1, 0, 1, 1), (0, 1, 1, 0)]),
    ({"managers": 0, "admins": 0}, [(1, 0, 1, 0), (0, 1, 1, 0)]),
    ({"managers": 2, "admins": 3}, [(1, 0, 1, 2), (0, 1, 1, 3)]),
    ({"owners": 2}, [(2, 0, 2, 1), (0, 2, 2, 1)]),
    ({"notices": 2}, [(2, 0, 2, 2), (0, 2, 2, 2)]),
])
def test_nobody_hears_the_same_notice_twice(monkeypatch, people, stages):
    assert _counts(monkeypatch, _urgent(**people), NOW, _later(6)) == stages


@pytest.mark.parametrize("seed", [
    _urgent(ack_at=NOW),
    _urgent(resolved_at=NOW),
    _urgent(ntype="NAVER_ORDER_CLAIMED"),
    _urgent(ntype="PRODUCTION_FLOOR_STOP"),
])
def test_not_waiting(monkeypatch, seed):
    assert _counts(monkeypatch, seed, NOW) == [(0, 0, 0, 0)]


def test_waiting_minutes_can_be_set(monkeypatch):
    monkeypatch.setenv("FOMS_ESCALATION_MINUTES", "10")
    assert _counts(monkeypatch, _urgent(), NOW, _later(5)) == [(0, 0, 1, 0), (1, 0, 1, 1)]


@pytest.mark.parametrize("ids, people, answer, order_of_work", [
    (None, None, (0, 0, 0), ""),
    ([1, 2, 3], [7, None, 8], (1, 2, 2), "badge screen push push push"),
    ([1], [], (1, 0, 0), "push"),
    ([], [7], (0, 1, 1), "badge screen"),
])
def test_delivery_after_commit(monkeypatch, ids, people, answer, order_of_work):
    def deliver(badge_home, screen_home, push_home, module):
        def call(_seeded):
            done = []

            def push(nid, db):
                done.append(("push", nid, db is db_session))
                if nid == 3:
                    raise ValueError("줄이 막혔다")
                return {"enqueued": nid == 1}

            def screen(users, payload):
                done.append(("screen", users, payload))
                return len(users)

            with monkeypatch.context() as patch:
                patch.setattr(badge_home, "invalidate_badge_cache_for_user_ids", lambda users: done.append(("badge", users)))
                patch.setattr(screen_home, "emit_erp_notification_to_users", screen)
                patch.setattr(push_home, "enqueue_push_for_notification", push)
                return module.finalize_escalation_delivery(db_session, ids, people), done
        return call

    # 옛 함수는 부를 때마다 원래 모듈에서 가져다 쓰므로 가짜도 그 모듈에 넣는다.
    seen = same(monkeypatch, lambda: None, deliver(badge_api, realtime_notifications, push_sender, old_escalation),
                deliver(escalation, escalation, escalation, escalation))
    result, done = seen["answer"]
    assert (result["pushed"], result["realtime_sent"], result["recipients"]) == answer
    assert " ".join(step[0] for step in done) == order_of_work
    assert len(seen["logs"]) == (1 if ids and 3 in ids else 0)
