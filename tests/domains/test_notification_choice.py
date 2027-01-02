"""사람마다 알림 끄기(설계서 docs/specs/2026-12-18-user-notification-choice_SPEC.md).

- 줄 목록(choice_catalog): 코드가 만드는 알림 종류는 협력사 전용 다섯 개를 빼고 모두 어느 한 줄에 든다. 줄 이름은 겹치지 않는다.
- 막는 자리: 받는 사람 상태 만들기 · 상태를 직접 만드는 길(긴급 호출 · 하우드 상담 · 지방 빠진 주문 · 공장 알람) ·
  폰 알림 · 화면 실시간 창 · 사내 공지 창. 자리마다 끈 사람에게는 안 가고, 안 끈 사람(대조군)은 그대로 받는다.
- 마지막 관리자 지키기(validate_off) · 긴급 호출 응답에 끈 사람 이름.
"""
from __future__ import annotations

import datetime
import sys
import types

import pytest
from flask import Flask

import foms.services.notifications.realtime_notifications as realtime_notifications
from db import db_session
from foms.services.notifications import choice_catalog as cc
from foms.services.notifications import haud_consult_alert as hca
from foms.services.notifications import push_sender
from foms.services.notifications import regional_missing_alert as rma
from foms.services.notifications.recipients import ensure_user_states
from foms.services.notices.service import notice_summary, pending_popups, unread_count
from foms.services.production import floor_alarm
from foms.services.production.floor_alarm_reads import Alarm, Plan, Reads
from models import (
    Notification,
    NotificationDeliveryStatus,
    NotificationPushSubscription,
    NotificationRecipientSource,
    NotificationUserState,
    User,
)
from tests.domains.test_notification_type_catalog import all_types
from tests.support.db_fixture import db  # noqa: F401
from tests.support.session_login import login_user as _login

WRITE_HEADERS = {"X-FOMS-Notification-Write": "1"}

# 설계서 §3 표 — 무리(그룹) 순서와 줄 이름.
SPEC_GROUPS = ["urgent", "drawing", "production", "shipment", "remake_as", "sales", "consult", "naver",
               "partner_order", "notice", "admin"]


def _user(username, *, role="STAFF", team="CS", off=None, active=True, name=None):
    user = User(username=username, password="x", name=name or username, role=role, team=team, is_active=active,
                notification_off=off)
    db_session.add(user)
    db_session.flush()
    return user


# ---------------------------------------------------------------------------
# 줄 목록
# ---------------------------------------------------------------------------

def test_every_code_created_type_belongs_to_one_line_except_partner_only():
    missing = sorted(t for t in all_types() - cc.PARTNER_ONLY_TYPES if cc.item_key_for_type(t) is None)
    assert missing == [], f"어느 알림 줄에도 없는 종류 — choice_catalog 에 넣어 주세요: {missing}"
    # 협력사 전용 여섯 개는 사용자 수정 화면(본사 직원)에 보이지 않는다.
    assert len(cc.PARTNER_ONLY_TYPES) == 7
    assert all(cc.item_key_for_type(t) is None for t in cc.PARTNER_ONLY_TYPES)


def test_groups_follow_spec_order_and_keys_are_unique():
    assert [g.key for g in cc.GROUPS] == SPEC_GROUPS
    keys = [item.key for g in cc.GROUPS for item in g.items]
    assert len(keys) == len(set(keys)) == len(cc.ALL_ITEM_KEYS)
    types_ = [t for g in cc.GROUPS for item in g.items for t in item.types]
    assert len(types_) == len(set(types_)), "한 종류가 두 줄에 들었습니다"
    assert all(item.label for g in cc.GROUPS for item in g.items)
    urgent = next(g for g in cc.GROUPS if g.key == "urgent")
    assert all(item.note == "끄면 빨간 긴급 창도 뜨지 않습니다." for item in urgent.items)


def test_type_lookup_exact_then_prefix():
    assert cc.item_key_for_type("URGENT_MENTION") == "urgent_mention"
    assert cc.item_key_for_type(" urgent_mention ") == "urgent_mention"
    assert cc.item_key_for_type("PRODUCTION_FLOOR_STOP_HOLD") == "production_floor_stop"
    assert cc.item_key_for_type("PRODUCTION_FLOOR_NEW_GIVEN") == "production_floor_stop"
    assert cc.item_key_for_type("PRODUCTION_FLOOR_NOTICE_DEFECT") == "production_floor_notice"
    assert cc.item_key_for_type(None) is None and cc.item_key_for_type("NO_SUCH_TYPE") is None


def test_normalize_and_read_off_drop_unknown_and_sort():
    assert cc.normalize_off(["remake", "nope", "urgent_mention", "remake"]) == ["remake", "urgent_mention"]
    assert cc.normalize_off([]) is None
    assert cc.read_off(types.SimpleNamespace(notification_off=["remake", 3, "x"])) == frozenset({"remake"})
    assert cc.read_off(types.SimpleNamespace(notification_off=None)) == frozenset()


def test_users_who_turned_off_is_one_query_and_only_matching_line(db):
    a = _user("off-a", off=["urgent_mention"])
    b = _user("off-b", off=["remake"])
    c = _user("off-c")
    assert cc.users_who_turned_off(db, [a.id, b.id, c.id], "URGENT_MENTION") == {a.id}
    assert cc.users_who_turned_off(db, [a.id, b.id, c.id], "REMAKE_REGISTERED") == {b.id}
    assert cc.users_who_turned_off(db, [a.id], "NO_SUCH_TYPE") == set()
    assert cc.users_who_turned_off(db, [], "URGENT_MENTION") == set()


# ---------------------------------------------------------------------------
# 마지막 관리자 지키기
# ---------------------------------------------------------------------------

def test_last_active_admin_cannot_turn_off_admin_lines(db):
    admin = _user("only-admin", role="ADMIN", team=None)
    msg = cc.validate_off(db, admin, ["account_requests"])
    assert msg and "한 명은 있어야 합니다" in msg and "'" in msg
    assert cc.validate_off(db, admin, ["remake"]) is None  # 관리 줄이 아니면 괜찮다


def test_second_admin_lets_first_turn_off_until_both_off(db):
    first = _user("admin-1", role="ADMIN", team=None)
    second = _user("admin-2", role="ADMIN", team=None)
    assert cc.validate_off(db, first, ["account_requests", "worker_status"]) is None
    second.notification_off = ["worker_status"]
    db.flush()
    assert "한 명은 있어야 합니다" in cc.validate_off(db, first, ["worker_status"])
    # 꺼진 관리자는 세지 않는다.
    second.notification_off, second.is_active = None, False
    db.flush()
    assert cc.validate_off(db, first, ["account_requests"]) is not None


def test_last_admin_cannot_be_demoted_while_only_one_receiving(db):
    admin = _user("demote-admin", role="ADMIN", team=None)
    _user("other-admin", role="ADMIN", team=None, off=["account_requests", "worker_status", "area_returned"])
    saving = types.SimpleNamespace(id=admin.id, role="STAFF", is_active=True)  # 저장할 값(역할을 직원으로 내림)
    assert "한 명은 있어야 합니다" in cc.validate_off(db, saving, None)


def test_non_admin_save_is_not_blocked(db):
    _user("admin-x", role="ADMIN", team=None, off=["account_requests"])
    staff = _user("staff-x")
    # 관리자가 그 줄을 이미 껐더라도 직원 저장은 막지 않는다 — 직원은 관리자 수를 바꾸지 않는다.
    assert cc.validate_off(db, staff, ["account_requests"]) is None


# ---------------------------------------------------------------------------
# 막는 자리 1: 받는 사람 상태 만들기
# ---------------------------------------------------------------------------

def test_ensure_user_states_skips_turned_off(db):
    off = _user("es-off", off=["remake"])
    on = _user("es-on")
    note = Notification(notification_type="REMAKE_REGISTERED", target_type="USER", title="재시공", message="m")
    db.add(note)
    db.flush()
    made = ensure_user_states(db, note, [(off.id, NotificationRecipientSource.TARGET_USER),
                                         (on.id, NotificationRecipientSource.TARGET_USER)])
    assert {s.user_id for s in made} == {on.id}


def test_ensure_user_states_urgent_mention(db):
    off = _user("es2-off", off=["urgent_mention"])
    on = _user("es2-on", off=["remake"])
    note = Notification(notification_type="URGENT_MENTION", target_type="USER", title="긴급", message="m")
    db.add(note)
    db.flush()
    made = ensure_user_states(db, note, {off.id: NotificationRecipientSource.TARGET_USER,
                                         on.id: NotificationRecipientSource.TARGET_USER}.items())
    assert {s.user_id for s in made} == {on.id}


# ---------------------------------------------------------------------------
# 막는 자리 2: 상태를 직접 만드는 길
# ---------------------------------------------------------------------------

def test_urgent_call_skips_turned_off_and_names_them(client, db, monkeypatch):
    monkeypatch.setattr("foms.services.notifications.realtime_notifications.emit_erp_notification_to_users",
                        lambda ids, payload: 0)
    sender = _user("uc-sender", name="보낸이")
    off_id = _user("uc-off", name="김철수", off=["urgent_mention"]).id
    on_id = _user("uc-on", name="이영희").id
    db.commit()
    _login(client, sender)
    res = client.post("/erp/api/urgent-call", json={"target_user_ids": [off_id, on_id], "message": "확인 부탁"},
                      headers=WRITE_HEADERS)
    body = res.get_json()
    assert res.status_code == 200, body
    assert body["data"]["turned_off_names"] == ["김철수"] and body["data"]["sent_count"] == 1
    assert [n.target_user_id for n in db.query(Notification).all()] == [on_id]
    assert {s.user_id for s in db.query(NotificationUserState).all()} == {on_id}


def test_urgent_call_all_turned_off_creates_nothing(client, db):
    sender = _user("uc2-sender", name="보낸이")
    off = _user("uc2-off", name="김철수", off=["urgent_mention"])
    db.commit()
    _login(client, sender)
    res = client.post("/erp/api/urgent-call", json={"target_user_ids": [off.id], "message": "확인 부탁"},
                      headers=WRITE_HEADERS)
    body = res.get_json()
    assert res.status_code == 422 and body["success"] is False
    assert body["data"]["all_turned_off"] is True and body["data"]["turned_off_names"] == ["김철수"]
    assert "김철수님은 긴급 호출을 꺼 두었습니다." in body["message"]
    assert db.query(Notification).count() == 0


def test_haud_consult_alert_skips_turned_off(db, monkeypatch):
    monkeypatch.setattr(push_sender, "enqueue_push_for_notification", lambda nid, db=None: {"enqueued": True})
    off = _user("haud-off", role="ADMIN", team="", off=[cc.item_key_for_type(hca.NOTIFICATION_TYPE)])
    on = _user("haud-on")
    monkeypatch.setattr(hca, "eligible_recipient_ids", lambda _db: {off.id, on.id})
    monkeypatch.setattr(hca, "_recently_alerted", lambda *a, **k: False)
    from tests.domains import test_haud_consult_alert as base  # 같은 준비물(주문 · 상담방 연결 · 글)
    order = base._order()
    base._link(order)
    db.commit()
    alerts = hca.build_haud_consult_alerts(db, base._message(), now=base.NOW)
    assert {a.user_id for a in alerts} == {on.id}


def test_regional_missing_alert_skips_turned_off(db):
    off = _user("reg-off", off=[cc.item_key_for_type(rma.NOTIFICATION_TYPE)])
    on = _user("reg-on")
    made = rma._make_notifications(db, [off.id, on.id], 3)
    assert {a.user_id for a in made} == {on.id}
    assert {n.target_user_id for n in db.query(Notification).all()} == {on.id}


def test_floor_alarm_save_skips_turned_off_lines(db):
    off = _user("fl-off", team="PRODUCTION", off=["production_floor_stop"])
    on = _user("fl-on", team="PRODUCTION", off=["production_floor_notice"])
    now = datetime.datetime(2026, 12, 18, 3, 0)
    reads = Reads(db, now, now.date())
    plan = Plan(alarms=[
        Alarm(user_id=off.id, ntype="PRODUCTION_FLOOR_STOP_HOLD", title="멈춤", message="m"),
        Alarm(user_id=on.id, ntype="PRODUCTION_FLOOR_STOP_HOLD", title="멈춤", message="m"),
        Alarm(user_id=off.id, ntype="PRODUCTION_FLOOR_NOTICE_DEFECT", title="띠", message="m"),
        Alarm(user_id=on.id, ntype="PRODUCTION_FLOOR_NOTICE_DEFECT", title="띠", message="m"),
    ])
    out = floor_alarm.Outbox()
    floor_alarm.save(db, reads, plan, out)
    got = {(n.target_user_id, n.notification_type) for n in db.query(Notification).all()}
    assert got == {(on.id, "PRODUCTION_FLOOR_STOP_HOLD"), (off.id, "PRODUCTION_FLOOR_NOTICE_DEFECT")}
    assert {(uid, body["notification_id"]) for uid, body, _new in out.sent} == {
        (n.target_user_id, n.id) for n in db.query(Notification).all()}


# ---------------------------------------------------------------------------
# 막는 자리 3: 폰 알림
# ---------------------------------------------------------------------------

class _Recorder:
    def __init__(self):
        self.calls = []

    def __call__(self, subscription_info, data, **kwargs):
        self.calls.append(subscription_info["endpoint"])


def test_push_sender_skips_turned_off_even_with_state(db, monkeypatch):
    monkeypatch.setenv("FOMS_WEB_PUSH_ENABLED", "1")
    rec = _Recorder()
    mod = types.ModuleType("pywebpush")
    mod.webpush = rec
    mod.WebPushException = type("WebPushException", (Exception,), {})
    monkeypatch.setitem(sys.modules, "pywebpush", mod)
    off = _user("ps-off", off=["urgent_mention"])
    on = _user("ps-on")
    note = Notification(notification_type="URGENT_MENTION", target_type="USER", title="t", message="m", is_urgent=True)
    db.add(note)
    db.flush()
    for user in (off, on):  # 다른 길로 상태가 이미 생긴 경우
        db.add(NotificationUserState(notification_id=note.id, user_id=user.id,
                                     recipient_source=NotificationRecipientSource.TARGET_USER,
                                     last_delivery_status=NotificationDeliveryStatus.PENDING))
        db.add(NotificationPushSubscription(user_id=user.id, endpoint=f"https://fcm.googleapis.com/send/{user.id}",
                                            p256dh="p", auth="a"))
    db.flush()
    result = push_sender.send_push_for_notification(note.id, db=db)
    assert result["sent"] == 1
    assert rec.calls == [f"https://fcm.googleapis.com/send/{on.id}"]


# ---------------------------------------------------------------------------
# 막는 자리 4: 화면 실시간 창
# ---------------------------------------------------------------------------

class _FakeSocketIO:
    def __init__(self):
        self.rooms = []

    def emit(self, event, data, room=None):
        self.rooms.append(room)


def test_realtime_emit_drops_turned_off_by_payload_type(app, db):
    off_id = _user("rt-off", off=["urgent_mention"]).id
    on_id = _user("rt-on").id
    db.commit()
    socketio = _FakeSocketIO()
    # 진짜 실시간 연결 값을 잠깐 바꿨다가 돌려놓는다 — 지워 버리면 같은 프로세스의 다음 소켓 시험이 깨진다.
    previous = app.config.get("_SOCKETIO_INSTANCE")
    app.config["_SOCKETIO_INSTANCE"] = socketio
    try:
        with app.app_context():
            sent = realtime_notifications.emit_erp_notification_to_users(
                [off_id, on_id], {"notification_type": "URGENT_MENTION", "urgent": True})
            assert sent == 1 and socketio.rooms == [f"user_{on_id}"]
            # 종류가 없는 신호(공장 알람 닫기 등)는 거르지 않는다.
            socketio.rooms.clear()
            assert realtime_notifications.emit_erp_notification_to_users([off_id], {"floor_closed": True}) == 1
    finally:
        app.config["_SOCKETIO_INSTANCE"] = previous


def test_realtime_emit_without_db_rows_sends_unknown_type_untouched():
    app = Flask(__name__)
    socketio = _FakeSocketIO()
    app.config["_SOCKETIO_INSTANCE"] = socketio
    with app.app_context():
        assert realtime_notifications.emit_erp_notification_to_users([1, 2], {"notification_type": "NO_SUCH"}) == 2


# ---------------------------------------------------------------------------
# 막는 자리 5: 사내 공지 창 · 안 읽은 수
# ---------------------------------------------------------------------------

def test_notice_popups_and_unread_hidden_when_turned_off(db):
    from foms.services.notices.service import create_notice

    admin = _user("nt-admin", role="ADMIN", team=None)
    off = _user("nt-off", off=[cc.item_key_for_type("FOMS_NOTICE")])
    on = _user("nt-on")
    db.commit()
    create_notice(db, admin, {
        "title": "공지", "body": "본문", "display_mode": "POPUP", "pinned": False, "starts_at": "", "ends_at": "",
        "audience": {"staff_all": True, "staff_teams": [], "partner_all": False, "partner_org_ids": []},
    })
    db.commit()
    assert unread_count(db, on) == 1 and len(pending_popups(db, on)) == 1
    assert unread_count(db, off) == 0 and pending_popups(db, off) == []
    assert notice_summary(db, off)["unread"] == 0


@pytest.mark.parametrize("key", ["remake", "urgent_mention"])
def test_turning_off_does_not_touch_existing_rows(db, key):
    """이미 쌓인 알림은 그대로 둔다 — 끈 뒤 새로 오는 것만 막는다."""
    user = _user(f"keep-{key}")
    note = Notification(notification_type="URGENT_MENTION", target_type="USER", title="t", message="m")
    db.add(note)
    db.flush()
    ensure_user_states(db, note, [(user.id, NotificationRecipientSource.TARGET_USER)])
    user.notification_off = [key]
    db.flush()
    assert db.query(NotificationUserState).filter_by(user_id=user.id).count() == 1
