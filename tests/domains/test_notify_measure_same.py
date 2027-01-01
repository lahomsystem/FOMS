"""나눈 당일 실측 알림이 옛 함수와 똑같이 예약하고 똑같이 보내는지 본다."""

import datetime as dt
import logging
import types

import pytest
from sqlalchemy.orm import Session

from db import db_session
from foms.api import notifications as old_badge
from foms.areas.notify.service import measure_same_day, measure_same_day_outbox, push_queue, realtime
from foms.services import channel_client
from foms.services.notifications import measure_same_day as old_day
from foms.services.notifications import measure_same_day_delivery as old_outbox
from foms.services.notifications import push_sender, realtime_notifications
from foms.services.sidefx_outbox import enqueue_side_effect
from models import OrderEvent
from tests.support.notify_same import NOW, order, person, same

pytestmark = pytest.mark.usefixtures("app")
TODAY = "2026-03-02"
OUTSIDE = logging.getLogger("outside")


@pytest.fixture(autouse=True)
def _fixed(monkeypatch):
    for module in (old_day, measure_same_day, old_outbox, measure_same_day_outbox):
        monkeypatch.setattr(module, "now_utc_naive", lambda: NOW)
        monkeypatch.setattr(module, "get_today_kst", lambda: dt.date(2026, 3, 2))
    for module in (old_outbox, measure_same_day_outbox):
        monkeypatch.setattr(module, "_EMPTY_GROUP_WARNED", False)
    monkeypatch.setenv("CHANNEL_GROUP_URGENT_MEASURE", "urgent-grp")


def _measured(date=TODAY, history=None):
    """오늘 실측인 주문 한 건."""
    row = order()
    row.is_erp_order, row.status, row.manager_name = True, "RECEIVED", "이영희"
    sent = {"channeltalk_push_urgent_measure": history} if history else {}
    row.structured_data = {**row.structured_data, "workflow": {"stage": "RECEIVED"}, **sent,
                           "schedule": {"measurement": {"date": date, "time": "15시"}}}
    db_session.flush()
    return row


def _waiting(date=TODAY, on=TODAY, history=None, **payload):
    """보낼 차례가 된 대기 줄 하나."""
    def seed():
        row = _measured(on, history)
        event = OrderEvent(order_id=row.id, event_type=old_day.EVENT_TYPE, payload={"date": date})
        db_session.add(event)
        db_session.flush()
        key = old_day.build_dedupe_key(row.id, date)
        return enqueue_side_effect(
            db_session, source_domain="ORDER_EVENT", source_id=event.id, effect_type=old_day.EFFECT_TYPE,
            payload={"order_id": row.id, "date": date, **payload}, dedupe_key=key, provider_idempotency_key=key)
    return seed


def _handle(monkeypatch, seed, answer=None, configured=True):
    def send(*args, **options):
        OUTSIDE.info("보냄 %r %r", args, sorted(options.items()))
        return answer

    monkeypatch.setattr(channel_client, "send_group_message", send)
    monkeypatch.setattr(channel_client, "is_configured", lambda: configured)

    def call(module):
        def handle(row):
            order_id = (row.payload or {}).get("order_id")
            try:
                return module.handle_measure_same_day_alert(row)
            except module.MeasureSameDayDeliveryError as exc:
                return "다시", str(exc)
            finally:
                found = db_session.get(old_outbox.Order, order_id) if order_id else None
                OUTSIDE.info("이력 %r", found and (found.structured_data or {}).get(old_outbox.HISTORY_KEY))
        return handle

    after = same(monkeypatch, seed, call(old_outbox), call(measure_same_day_outbox))
    return after["answer"], " / ".join(line[2] for line in after["logs"])


KEPT = [{"dedupe_key": f"meas_same_day:1:{TODAY}", "message_id": "m-0"}]


@pytest.mark.parametrize("seed, expected", [
    (_waiting(order_id=None), "payload 불완전"),
    (_waiting(order_id=True), "payload 불완전"),
    (_waiting(order_id="글자"), "payload 불완전"),
    (_waiting(date=" "), "payload 불완전"),
    (_waiting(order_id=99999), "order 99999 없음"),
    (_waiting(date="2026-03-01"), "날짜 지남"),
    (_waiting(on="2026-03-05"), "실측일에서 오늘이 빠짐"),
    (_waiting(history=KEPT), "이미 보냄"),
])
def test_alerts_that_are_not_sent(monkeypatch, seed, expected):
    answer, logs = _handle(monkeypatch, seed, {"success": True, "message_id": "m-1"})
    assert answer is None and expected in logs and "보냄 (" not in logs


@pytest.mark.parametrize("result, kept", [
    ({"success": True, "message_id": "m-1"}, "'m-1'"),
    ({"success": True}, "'sent'"),
    ({"success": False, "error": "test_server_blocked"}, "'test_server_blocked'"),
])
def test_sent_alert_is_kept_in_the_order(monkeypatch, result, kept):
    answer, logs = _handle(monkeypatch, _waiting(), result)
    assert answer is None and "보냄 ('urgent-grp'" in logs and kept in logs


@pytest.mark.parametrize("result", [None, "글자", {"success": False}])
def test_refused_alert_is_tried_again(monkeypatch, result):
    answer, logs = _handle(monkeypatch, _waiting(), result)
    assert answer[0] == "다시" and "channeltalk send failed" in answer[1] and "이력 None" in logs


def test_no_room_or_no_key(monkeypatch):
    _answer, logs = _handle(monkeypatch, _waiting(), configured=False)
    assert "채널톡 미설정" in logs and "not_configured" in logs
    monkeypatch.setenv("CHANNEL_GROUP_URGENT_MEASURE", "")
    _answer, logs = _handle(monkeypatch, _waiting())
    assert "보냄 (" not in logs


def test_row_outside_a_session():
    for module in (old_outbox, measure_same_day_outbox):
        row = types.SimpleNamespace(id=7)
        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(module, "Session", types.SimpleNamespace(object_session=lambda _row: None))
            with pytest.raises(module.MeasureSameDayDeliveryError, match="outbox row 7 is not attached"):
                module.handle_measure_same_day_alert(row)


def _reserve(module, actor):
    return lambda row: module.reserve_measure_same_day_alert(db_session, row, TODAY, actor, "order.save")


@pytest.mark.parametrize("named", [True, False])
def test_reserved_rows(monkeypatch, named):
    def seed():
        person("lee", team="SALES")
        actor.append(person("kim", team="SALES").id if named else None)
        return _measured().id

    actor = []
    after = same(monkeypatch, seed, lambda oid: _reserve(old_day, actor[-1])(oid),
                 lambda oid: _reserve(measure_same_day, actor[-1])(oid))
    assert after["answer"]["recipient_ids"] and after["answer"]["payload"] and after["states"]


def test_reserved_only_once_a_day(monkeypatch):
    after = same(monkeypatch, lambda: _waiting()().payload["order_id"],
                 _reserve(old_day, None), _reserve(measure_same_day, None))
    assert after["answer"] is None and any("같은 날 이미 예약됨" in line[2] for line in after["logs"])


def _entry(row, was_draft=False, before=()):
    return {"order": row, "origin_before": set(before), "origin_was_draft": was_draft, "verdict": TODAY}


def _collect(module):
    def call(entries):
        session = db_session()
        session.info[old_day._STATE] = dict(enumerate(entries))
        module._collect_pending(session)
        return session.info.pop(old_day._PENDING, None), session.info.get(old_day._STATE)
    return call


def test_only_live_orders_are_reserved(monkeypatch):
    def seed():
        person("lee", team="SALES")
        dropped, trashed = _measured(), _measured()
        db_session.delete(dropped)
        trashed.status = "DELETED"
        rows = [_measured(), _measured("2026-03-09"), _measured(), _measured()]
        return [_entry(None), _entry(dropped), _entry(trashed), _entry(rows[0]), _entry(rows[1]),
                _entry(rows[2], before=[TODAY]), _entry(rows[3], was_draft=True, before=[TODAY])]

    pending, state = same(monkeypatch, seed, _collect(old_day), _collect(measure_same_day))["answer"]
    assert len(pending) == 2 and state is None


def test_nothing_to_reserve(monkeypatch):
    for seed in (list, lambda: [_entry(None)]):
        assert same(monkeypatch, seed, _collect(old_day), _collect(measure_same_day))["answer"] == (None, None)


def test_failed_reservation_does_not_break_the_save(monkeypatch):
    def broken(*_args):
        raise RuntimeError("막힘")

    for module in (old_day, measure_same_day):
        monkeypatch.setattr(module, "reserve_measure_same_day_alert", broken)
    after = same(monkeypatch, lambda: [_entry(_measured())], _collect(old_day), _collect(measure_same_day))
    assert any("예약 실패" in line[2] and line[3] for line in after["logs"])


@pytest.mark.parametrize("broken, in_app", [("", True), ("", False), ("push", True), ("badge", True), ("screen", True)])
def test_steps_after_commit(monkeypatch, broken, in_app):
    def step(name):
        def call(*args, **options):
            OUTSIDE.info("%s %r %r", name, args, sorted(options))
            if name == broken:
                raise RuntimeError(name)
        return call

    session = types.SimpleNamespace(close=step("close"))
    for module in (push_sender, push_queue):
        monkeypatch.setattr(module, "enqueue_push_for_notification", step("push"))
    for module in (realtime_notifications, realtime):
        monkeypatch.setattr(module, "emit_erp_notification_to_users", step("screen"))
    monkeypatch.setattr(old_badge, "invalidate_badge_cache_for_user_ids", step("badge"))
    monkeypatch.setattr(measure_same_day, "invalidate_badge_cache_for_user_ids", step("badge"))
    for module in (old_day, measure_same_day):
        monkeypatch.setattr(module, "_session_factory", lambda: session)
        monkeypatch.setattr(module, "has_app_context", lambda: in_app)

    def call(module):
        return lambda _seeded: module.dispatch_measure_same_day_alert(
            notification_id=5, recipient_ids=[1, 2], payload={"a": 1})

    after = same(monkeypatch, lambda: None, call(old_day), call(measure_same_day))
    names = [line[2].split(" ")[0] for line in after["logs"] if line[0] == "outside"]
    assert names == ["push", "close", "badge", *["screen"] * in_app] and after["answer"] == 5


def test_listener_starts_once_and_only_when_asked(monkeypatch):
    heard = []

    def listens_for(target, name):
        return lambda func: heard.append((target, name)) or func

    monkeypatch.setattr(measure_same_day, "event", types.SimpleNamespace(listens_for=listens_for))
    monkeypatch.setattr(measure_same_day, "_LISTENERS_REGISTERED", False)
    measure_same_day.register_measure_same_day_listener()
    measure_same_day.register_measure_same_day_listener()
    assert heard == [(Session, name) for name in ("before_commit", "after_commit", "after_soft_rollback")]


def test_new_listener_is_not_running_yet():
    assert measure_same_day._LISTENERS_REGISTERED is False
