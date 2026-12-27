"""뒤에서 도는 알림(실시간 신호 · 상담 글 · 상차지 · 도면 마감 · 당일 실측)의 실패 · 경합 갈래가 옛 함수와 똑같은지 본다."""

import datetime as dt
import logging
import types

import pytest
from flask import current_app
from sqlalchemy.exc import IntegrityError, InvalidRequestError, OperationalError
from sqlalchemy.orm.exc import ObjectDeletedError

from db import db_session
from foms.areas.notify.service import (
    consult_alert, drawing_deadline, measure_same_day, push_queue, realtime, regional_missing, shipment_load_change,
)
from foms.services.notifications import (
    drawing_deadline_alert, haud_consult_alert, measure_same_day as old_measure, push_sender, realtime_notifications,
    regional_missing_alert, shipment_load_change as old_load,
)
from models import Notification
from tests.support.notify_same import NOW, NOW_UTC, notice, order, person, receiver, same

pytestmark = pytest.mark.usefixtures("in_app")
OUTSIDE = logging.getLogger("outside")
TODAY = dt.date(2026, 3, 2)
UID = "00000000-0000-4000-8000-000000000010"


@pytest.fixture
def in_app(app):
    with app.app_context():
        yield


def _note(name, fails=False):
    """부른 것을 적어 두는 가짜. `fails` 면 적은 뒤 넘어진다."""
    def call(*args, **_kwargs):
        OUTSIDE.info("%s %s", name, args)
        if fails:
            raise RuntimeError(f"{name} 실패")
        return {"enqueued": True}
    return call


def _outside(after):
    return [line[2] for line in after["logs"] if line[0] == "outside"]


def _pair(monkeypatch, seed, old, new, call):
    """`call(모듈, 심은 것)` 을 옛 모듈과 새 모듈로 한 번씩."""
    return same(monkeypatch, seed, lambda made: call(old, made), lambda made: call(new, made))


# 실시간 신호


@pytest.mark.parametrize("socket, number, sent", [
    (None, 7, False), ("ok", "7", True), ("ok", "글", False), ("broken", 7, False),
])
def test_production_drawing_signal(monkeypatch, socket, number, sent):
    fake = socket and types.SimpleNamespace(
        emit=lambda *args, **options: _note("emit", fails=socket == "broken")(*args, sorted(options.items())))
    monkeypatch.setitem(current_app.config, "_SOCKETIO_INSTANCE", fake)
    after = _pair(monkeypatch, lambda: None, realtime_notifications, realtime,
                  lambda module, _made: module.emit_production_drawing_changed(number))
    assert after["answer"] is sent
    assert bool(_outside(after)) is (socket is not None and number != "글")


@pytest.mark.parametrize("error", [
    None, InvalidRequestError("커밋 뒤라 못 읽는다"), OperationalError("select", {}, Exception("끊김")),
])
def test_turned_off_people_when_lookup_fails(monkeypatch, error):
    def lookup(*_args):
        if error:
            raise error
        return {3}
    for module in (realtime_notifications, realtime):
        monkeypatch.setattr(module, "users_who_turned_off", lookup)
    after = _pair(monkeypatch, lambda: None, realtime_notifications, realtime,
                  lambda module, _made: module._drop_turned_off([3, "4", "글"], "DRAWING_REVISION"))
    assert after["answer"] == ([3, "4", "글"] if error else ["4", "글"])
    assert bool(after["logs"]) is isinstance(error, OperationalError)


# 상담 글


@pytest.mark.parametrize("push_fails", [True, False])
@pytest.mark.parametrize("screen_fails", [True, False])
def test_consult_delivery_failures(monkeypatch, push_fails, screen_fails):
    monkeypatch.setattr(push_sender, "enqueue_push_for_notification", _note("push", push_fails))
    monkeypatch.setattr(push_queue, "enqueue_push_for_notification", _note("push", push_fails))
    for module in (haud_consult_alert, consult_alert):
        monkeypatch.setattr(module, "emit_erp_notification_to_users", _note("screen", screen_fails))

    def call(module, _made):
        alerts = [module.HaudConsultAlert(user, note, "글", "https://desk.example/1") for user, note in ((1, 11), (2, 12))]
        return module._deliver(db_session, alerts)
    after = _pair(monkeypatch, lambda: None, haud_consult_alert, consult_alert, call)
    assert after["answer"] is None
    assert [line.split(" ")[0] for line in _outside(after)] == ["push", "push", "screen", "screen"]


def test_consult_delivery_breaks_as_a_whole(monkeypatch):
    for module in (haud_consult_alert, consult_alert):
        monkeypatch.setattr(module, "build_haud_consult_alerts", lambda *_args, **_kwargs: ["알림"])
        monkeypatch.setattr(module, "_deliver", _note("deliver", fails=True))
    after = _pair(monkeypatch, lambda: None, haud_consult_alert, consult_alert,
                  lambda module, _made: module.alert_after_user_chat(db_session, {}, now=NOW))
    assert after["answer"] == 1 and ("commit",) in after["steps"] and ("rollback",) not in after["steps"]


# 지방 주문 누락


@pytest.mark.parametrize("found", [[], ["주문", "주문"]])
def test_regional_preview(monkeypatch, found):
    for module in (regional_missing_alert, regional_missing):
        monkeypatch.setattr(module, "find_missing_regional_orders",
                            lambda _db, now: types.SimpleNamespace(orders=found, unknown_registration=3))
    after = _pair(monkeypatch, lambda: person("cs", name="홍길동", team="CS"), regional_missing_alert, regional_missing,
                  lambda module, _made: module.preview_regional_missing_alerts(db_session, now=NOW_UTC))
    assert after["answer"] == {"missing": len(found), "unknown_registration": 3, "eligible_recipients": int(bool(found))}
    assert db_session.query(Notification).count() == 0


# 상차지


@pytest.fixture
def loads(monkeypatch):
    for module in (old_load, shipment_load_change):
        monkeypatch.setattr(module, "now_utc_naive", lambda: NOW)
        monkeypatch.setattr(module, "get_today_kst", lambda: TODAY)
    monkeypatch.setattr(push_sender, "enqueue_push_for_notification", _note("push"))
    monkeypatch.setattr(push_queue, "enqueue_push_for_notification", _note("push"))
    monkeypatch.setattr(realtime_notifications, "emit_erp_notification_to_users", _note("screen"))
    monkeypatch.setattr(realtime, "emit_erp_notification_to_users", _note("screen"))


def _loaded(workers, before, now_place, *, told=False, day="2026-03-03"):
    """상차지를 바꾼 주문 한 건. `before` 는 사슬의 처음 값, `now_place` 는 지금 값이다."""
    def seed():
        installer = person("installer", name="홍길동", team="SHIPMENT")
        row = order()
        row.structured_data = {
            **row.structured_data,
            "items": [{"product_name": "붙박이장", "uid": UID, "shipment_load": now_place, "load": now_place}],
            "schedule": {"construction": {"date": day}},
            "shipment": {"construction_workers": workers, "item_load": {UID: now_place},
                         "load_chain": {"at": "2026-03-02T10:00:00+09:00", "from": {UID: before}}},
        }
        if told:
            receiver(notice(old_load.NOTIFICATION_TYPE, order_id=row.id), installer)
        db_session.flush()
        return row
    return seed


def _notify(module, row, changes=None):
    names = module.notify_load_change(
        db_session, row, {UID: (1, 2)} if changes is None else changes, actor_user_id=None, actor_name="김철수",
        forget_badges=_note("badge"))
    rows = db_session.query(Notification).order_by(Notification.id).all()
    return names, [(note.title, note.message, note.facts, note.target_manager_name) for note in rows]


@pytest.mark.parametrize("workers", [[], ["없는사람"]])
def test_nobody_loads(monkeypatch, loads, workers):
    after = _pair(monkeypatch, _loaded(workers, 1, 2), old_load, shipment_load_change, _notify)
    assert after["answer"] == ([], []) and _outside(after) == []


def test_nothing_changed(monkeypatch, loads):
    after = _pair(monkeypatch, _loaded(["홍길동"], 1, 2), old_load, shipment_load_change,
                  lambda module, row: _notify(module, row, {}))
    assert after["answer"] == ([], [])


@pytest.mark.parametrize("told", [True, False])
@pytest.mark.parametrize("moved", [True, False])
@pytest.mark.parametrize("day", ["2026-03-03", "2026-03-20"])
def test_load_moves_back_or_on(monkeypatch, loads, told, moved, day):
    """처음 값으로 돌아왔으면 새로 알리지 않고, 앞 알림이 있으면 지운다."""
    for module in (old_load, shipment_load_change):
        monkeypatch.setattr(module, "_moves_of", lambda _order: [("붙박이장", 1, 2)] if moved else [])
        monkeypatch.setattr(module, "load_chain_age_seconds", lambda _order: 5.0)
    after = _pair(monkeypatch, _loaded(["홍길동"], 1, 2, told=told, day=day), old_load, shipment_load_change, _notify)
    names, notes = after["answer"]
    assert names == (["홍길동"] if moved else []) and len(notes) == int(moved) == len(after["states"])
    kinds = [line.split(" ")[0] for line in _outside(after)]
    assert ("push" in kinds) is (moved and not told and day == "2026-03-03")
    assert ("badge" in kinds) is (moved or told)


# 도면 마감


def test_another_worker_sent_while_waiting(monkeypatch):
    """잠금을 기다리는 사이 다른 워커가 보냈으면 다시 보내지 않고, 그날은 더 보지 않는다."""
    now = dt.datetime(2026, 3, 3, 9, 0)
    due = types.SimpleNamespace(order_id=7)
    answers = []
    for module in (drawing_deadline_alert, drawing_deadline):
        module.reset_process_memory()
        monkeypatch.setattr(module, "alert_enabled", lambda: True)
        monkeypatch.setattr(module, "is_business_day", lambda _day: True)
        monkeypatch.setattr(module, "in_morning", lambda _now: True)
        monkeypatch.setattr(module, "due_alerts", lambda _db, _day: (4, [due]))
        monkeypatch.setattr(module, "drop_outsource", lambda _db, dues: dues)
        monkeypatch.setattr(module, "read_sent", lambda _db: "앞")
        monkeypatch.setattr(module, "_lock_state_row", lambda _db: "줄")
        monkeypatch.setattr(module, "_sent_map", lambda _row: "뒤")
        monkeypatch.setattr(module, "sent_today", lambda sent, _day: sent == "뒤")
        monkeypatch.setattr(module, "still_waiting", _note("still", fails=True))
        monkeypatch.setattr(module, "_send", _note("send", fails=True))
        answers.append([module.run_drawing_deadline_alerts(db_session, now=now) for _again in range(2)])
        module.reset_process_memory()
    assert answers[0] == answers[1]
    assert [(made["checked"], made["due"], made["sent"]) for made in answers[1]] == [(4, 1, 0), (0, 0, 0)]


# 당일 실측


def test_order_deleted_before_commit():
    class Gone:
        @property
        def schedule_dates(self):
            raise ObjectDeletedError(None, "지운 주문")
    answers = [module._final_verdict({"order": Gone(), "origin_before": set(), "origin_was_draft": False})
               for module in (old_measure, measure_same_day)]
    assert answers == [None, None]


@pytest.mark.parametrize("values, in_trash, gone", [
    ({}, False, False), ({}, True, True), ({"deleted_at": NOW}, False, True), ({"status": "deleted"}, False, True),
    ({"status": None}, False, False),
])
def test_deleted_orders(values, in_trash, gone):
    row = types.SimpleNamespace(**values)
    session = types.SimpleNamespace(deleted=[row] if in_trash else [])
    assert [module._is_deleted(session, row) for module in (old_measure, measure_same_day)] == [gone, gone]


@pytest.mark.parametrize("booked", [True, False])
def test_order_already_waiting_to_be_sent(monkeypatch, booked):
    """한 거래에서 이미 예약한 주문은 다시 예약하지 않는다."""
    def call(module, row):
        info = db_session().info
        kept = {row.id: "앞 예약"} if booked else {}
        monkeypatch.setattr(module, "_final_verdict", lambda _entry: "2026-03-02")
        monkeypatch.setattr(module, "reserve_measure_same_day_alert",
                            lambda _session, number, *args: OUTSIDE.info("예약 %s %s", number, args) or "새 예약")
        info[module._STATE], info[module._PENDING] = {1: {"order": row}}, kept
        try:
            module._collect_pending(db_session())
            return list(info[module._PENDING].values())
        finally:
            info.pop(module._STATE, None)
            info.pop(module._PENDING, None)
    after = _pair(monkeypatch, order, old_measure, measure_same_day, call)
    assert after["answer"] == (["앞 예약"] if booked else ["새 예약"])
    assert len(_outside(after)) == (0 if booked else 1)


@pytest.mark.parametrize("error", [IntegrityError("insert", {}, Exception("겹침")), RuntimeError("다른 오류")])
def test_two_saves_reserve_at_once(monkeypatch, error):
    def refuse(*_args):
        raise error
    for module in (old_measure, measure_same_day):
        monkeypatch.setattr(module, "_reserve_rows", refuse)

    def call(module, row):
        try:
            return module.reserve_measure_same_day_alert(db_session, row.id, "2026-03-02", None, "system")
        finally:
            OUTSIDE.info("표지 %s", module._RESERVING in db_session().info)
    after = _pair(monkeypatch, order, old_measure, measure_same_day, call)
    assert after["answer"] == (None if isinstance(error, IntegrityError) else ("RuntimeError", "다른 오류"))
    assert _outside(after) == ["표지 False"]


def test_missing_order_is_not_reserved(monkeypatch):
    after = _pair(monkeypatch, lambda: None, old_measure, measure_same_day,
                  lambda module, _made: module.reserve_measure_same_day_alert(db_session, 999, "2026-03-02", None, "system"))
    assert after["answer"] is None
