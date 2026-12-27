"""고친 출고 바뀜 · 상담 새 글 · 지방 주문 누락 알림이 옛 함수와 똑같이 남기는지 본다."""

import logging
import types

import pytest
from flask import session as web_session
from sqlalchemy.orm import Session

from db import db_session
from foms.api import notifications as old_api
from foms.areas.notify.service import consult_alert, push_queue, regional_missing, shipment_change, shipment_change_text
from foms.services.notifications import (
    haud_consult_alert,
    push_sender,
    realtime_notifications,
    regional_missing_alert,
)
from foms.services.notifications import shipment_change as old_shipment
from models import OrderEvent
from tests.support.notify_same import NOW, NOW_UTC, notice, order, person, same

pytestmark = pytest.mark.usefixtures("app")
OUTSIDE = logging.getLogger("outside")
CHAT = {"type": "message", "entity": {
    "chatType": "userChat", "chatId": "uc-1", "personType": "user", "channelId": "ch-1", "personId": "u-1",
    "plainText": "설치 일정이 언제인가요?"}}


def _note(name, answer=None):
    def call(*args, **options):
        OUTSIDE.info("%s %r", name, args)
        return answer
    return call


@pytest.fixture(autouse=True)
def _fixed(monkeypatch):
    for module in (push_sender, push_queue):
        monkeypatch.setattr(module, "enqueue_push_for_notification", _note("push", {"enqueued": True}))
    monkeypatch.setattr(old_api, "invalidate_badge_cache_for_user_ids", _note("badge"))
    monkeypatch.setattr(shipment_change, "invalidate_badge_cache_for_user_ids", _note("badge"))
    for module in (old_shipment, shipment_change):
        monkeypatch.setattr(module, "now_utc_naive", lambda: NOW)
    monkeypatch.setattr(shipment_change, "enqueue_push_for_notification", _note("push"))
    for module in (realtime_notifications, shipment_change):
        monkeypatch.setattr(module, "emit_erp_notification_to_users", _note("screen"))
    for module in (haud_consult_alert, consult_alert, old_shipment, shipment_change):
        monkeypatch.setattr(module, "has_app_context", lambda: True)
    for module in (haud_consult_alert, consult_alert):
        monkeypatch.setattr(module, "emit_erp_notification_to_users", _note("screen"))


def _staff(off=None):
    """알림을 받는 상담 담당과 관리자, 못 받는 영업."""
    person("kim", team="CS", notification_off=off)
    person("lee", team="SALES")
    person("park", team="CONSTRUCTION")


def _order(**columns):
    row = order()
    for name, value in {"is_erp_order": True, "status": "RECEIVED", **columns}.items():
        setattr(row, name, value)
    db_session.flush()
    return row


def _outside(after):
    return [line[2].split(" ")[0] for line in after["logs"] if line[0] == "outside"]


# 상담 새 글


def _chat(off=None, orderer="하우드", again=False):
    def seed():
        _staff(off)
        row = _order(is_regional=True)
        row.structured_data = {"parties": {"customer": {"name": "홍길동"}, "orderer": {"name": orderer}}}
        db_session.add(OrderEvent(order_id=row.id, event_type="SHARE_CONSULT_DELIVERED",
                                  payload={"user_chat_id": "uc-1", "status": "sent"}))
        if again:
            db_session.add(OrderEvent(order_id=row.id, event_type="HAUD_CONSULT_ALERTED", created_at=NOW,
                                      payload={"user_chat_id": "uc-1"}))
    return seed


@pytest.mark.parametrize("seed, sent", [
    (_chat(), 1), (_chat(orderer="라홈"), 0), (_chat(again=True), 0),
    (_chat(off=["haud_consult_message"]), 0),
])
def test_consult_alert(monkeypatch, seed, sent):
    def call(module):
        return lambda _seeded: module.alert_after_user_chat(db_session, CHAT, now=NOW)

    after = same(monkeypatch, seed, call(haud_consult_alert), call(consult_alert))
    assert after["answer"] == sent == len(after["states"]) == len(after["events"])
    assert _outside(after) == ["push", "screen"] * sent


# 지방 주문 누락


@pytest.mark.parametrize("off", [None, ["regional_order"]])
@pytest.mark.parametrize("missing", [True, False])
def test_regional_missing(monkeypatch, off, missing):
    def seed():
        _staff(off)
        if missing:
            _order(created_at=NOW, address="부산 해운대구 우동 1")

    def call(module):
        def sweep(_seeded):
            counts, alerts = module.sweep_regional_missing_alerts(db_session, now=NOW_UTC)
            db_session.flush()
            again = module.sweep_regional_missing_alerts(db_session, now=NOW_UTC)[0]
            return counts, [alert.socket_payload() for alert in alerts], again
        return sweep

    after = same(monkeypatch, seed, call(regional_missing_alert), call(regional_missing))
    counts, alerts, again = after["answer"]
    assert counts["missing"] == int(missing) and again["notifications"] == 0
    assert len(alerts) == len(after["events"]) == int(missing and not off)


@pytest.mark.parametrize("dialect", ["postgresql", "sqlite"])
def test_waiting_locks(dialect):
    def used(call):
        steps = []
        call(types.SimpleNamespace(
            get_bind=lambda: types.SimpleNamespace(dialect=types.SimpleNamespace(name=dialect)),
            execute=lambda statement, values: steps.append((str(statement), values)),
            get=lambda *args, **options: steps.append((args, options))))
        return steps

    chat = used(lambda db: consult_alert._lock_chat(db, "uc-1"))
    assert chat == used(lambda db: haud_consult_alert._lock_chat(db, "uc-1"))
    state = used(regional_missing._lock_state)
    assert state == used(regional_missing_alert._lock_state)
    assert (len(chat), len(state)) == ((1, 2) if dialect == "postgresql" else (0, 1))


# 출고 바뀜


def _moved(earlier=None):
    """시공일을 옮긴 주문. `earlier` 는 조금 전에 나간 알림의 글이다."""
    def seed():
        _staff()
        row = _order()
        if earlier:
            notice("SHIPMENT_ORDER_CHANGED", order_id=row.id, message=earlier.format(row.id),
                   facts={"kind": "shipment_date_changed", "date_from": "2026-03-04", "date_to": "2026-03-05"})
        return row.id
    return seed


@pytest.mark.parametrize("earlier", [None, "주문 #{} — 시공일 3/4 → 3/5", "망가진 글"])
@pytest.mark.parametrize("before", ["2026-03-05", ""])
@pytest.mark.parametrize("in_app", [True, False])
def test_shipment_change(monkeypatch, earlier, before, in_app):
    for module in (old_shipment, shipment_change):
        monkeypatch.setattr(module, "has_app_context", lambda: in_app)

    def call(module):
        def change(order_id):
            row = db_session.get(module.Order, order_id)
            sent = module.apply_shipment_change_alert(
                db_session, row, from_dates=before, to_dates="2026-03-09,2026-03-10", actor_name="이영희",
                item_move=("2026-03-05", "2026-03-09"))
            if sent is None:
                return None
            module.finalize_shipment_change_alert(db_session, sent)
            return {name: getattr(sent, name) for name in sent.__dataclass_fields__}
        return change

    after = same(monkeypatch, _moved(earlier), call(old_shipment), call(shipment_change))
    if not before:
        assert after["answer"] is None
        return
    screens = (["screen"] if earlier else ["push", "screen"]) if in_app else []
    assert _outside(after) == ["badge", *screens]
    first = "3/4" if earlier and "→" in earlier else "3/5"
    assert f"시공일 {first} → 3/9" in after["answer"]["message"]


def test_shipment_commit_steps(monkeypatch):
    def seed():
        _staff()
        rows = [_order() for _ in range(2)]
        db_session.delete(rows[1])
        return [row.id for row in rows]

    def call(module):
        def save(ids):
            session = db_session()
            changes = {oid: {"from": "2026-03-05", "to": "2026-03-09"} for oid in [*ids, 99999]}
            with monkeypatch.context() as patch:
                patch.setattr("foms.services.order_date_sync.pending_construction_date_changes", lambda _s: changes)
                patch.setattr(module, "pending_construction_date_changes", lambda _s: changes, raising=False)
                module._apply_pending_alerts(session)
                module._apply_pending_alerts(session)
            module._finalize_pending_alerts(session)
            return module._PENDING_DISPATCH in session.info
        return save

    after = same(monkeypatch, seed, call(old_shipment), call(shipment_change))
    assert after["answer"] is False and _outside(after) == ["badge", "push", "screen"]


@pytest.mark.parametrize("cookie", [None, "", "글자", "0", " 12 ", 12, "²"])
def test_who_changed_it(app, cookie):
    def asked(module):
        people = types.SimpleNamespace(get=lambda _model, uid: types.SimpleNamespace(name=f" 홍길동{uid} "))
        try:
            return module._resolve_actor(people)
        except ValueError as exc:
            return str(exc)

    with app.test_request_context("/"):
        web_session["user_id"] = cookie
        assert asked(shipment_change) == asked(old_shipment)
    assert asked(shipment_change) == asked(old_shipment)


def test_shipment_link():
    for data in (None, {}, {"schedule": {"construction": {"date": "2026-03-09,2026-03-10"}}},
                 {"items": [{"construction_date": "2026-03-11"}]}):
        assert shipment_change_text.shipment_change_deep_link(data) == old_shipment.shipment_change_deep_link(data)


def test_shipment_listener_starts_once_and_only_when_asked(monkeypatch):
    assert shipment_change._LISTENERS_REGISTERED is False
    heard = []

    def listens_for(target, name):
        return lambda func: heard.append((target, name)) or func

    monkeypatch.setattr(shipment_change, "event", types.SimpleNamespace(listens_for=listens_for))
    monkeypatch.setattr(shipment_change, "_LISTENERS_REGISTERED", False)
    shipment_change.register_shipment_change_alert_listener()
    shipment_change.register_shipment_change_alert_listener()
    assert heard == [(Session, name) for name in
                     ("before_flush", "before_commit", "after_commit", "after_soft_rollback")]
