"""시공팀은 알림을 받지 않는다 — 사장님 2026-12-12 "그냥 시공팀은 알람을 안 받게 하자".

막는 자리: 받는 사람 상태 만들기 · 휴대폰 푸시 · 실시간 알림 방 · 목록 · 배지 · 다시 띄우기 · 긴급 호출 대상.
대조군: 같은 알림을 다른 팀(CS)은 그대로 받는다.
"""
from pathlib import Path

from db import db_session
from foms.services.notifications.muted_teams import is_notification_muted, muted_user_ids, team_is_muted
from foms.services.notifications.recipients import ensure_user_states, resolve_recipients_for_notification
from models import Notification, NotificationRecipientSource, NotificationUserState
from tests.support.db_fixture import db  # noqa: F401
from tests.support.notification_seed import mk_notification, mk_user
from tests.support.session_login import login_by_user_id, login_user

ROOT = Path(__file__).resolve().parents[2]
WRITE_HEADERS = {"X-FOMS-Notification-Write": "1"}


def _state(notif, user):
    """예전에 쌓인 알림처럼 상태 줄을 직접 만든다(새 규칙 이전 자료)."""
    db_session.add(NotificationUserState(notification_id=notif.id, user_id=user.id,
                                         recipient_source=NotificationRecipientSource.TARGET_USER))
    db_session.flush()


def test_팀_판정은_대소문자_공백을_가리지_않는다():
    assert team_is_muted("CONSTRUCTION") and team_is_muted(" construction ")
    assert not team_is_muted("CS") and not team_is_muted(None) and not team_is_muted("")
    assert not is_notification_muted(None)


def test_전체_알림에서_시공팀만_빠진다(db):
    crew = mk_user("mute_c1", "시공1", role="STAFF", team="CONSTRUCTION")
    crew_lower = mk_user("mute_c2", "시공2", role="ADMIN", team="construction")  # 권한과 상관없이 시공팀이면 막는다
    cs = mk_user("mute_cs", "상담", role="STAFF", team="CS")
    notif = mk_notification(target_type="ALL")
    created = ensure_user_states(db, notif, resolve_recipients_for_notification(db, notif))
    got = {s.user_id for s in created}
    assert cs.id in got  # 대조군: 다른 팀은 받는다
    assert crew.id not in got and crew_lower.id not in got
    assert muted_user_ids(db, [crew.id, crew_lower.id, cs.id]) == {crew.id, crew_lower.id}


def test_시공팀을_콕_집은_알림도_상태가_안_생긴다(db):
    crew = mk_user("mute_c3", "시공3", role="STAFF", team="CONSTRUCTION")
    team_notif = mk_notification(target_type="TEAM", target_team="CONSTRUCTION")
    user_notif = mk_notification(target_type="USER", target_user_id=crew.id)
    for n in (team_notif, user_notif):
        assert ensure_user_states(db, n, resolve_recipients_for_notification(db, n)) == []
    assert db_session.query(NotificationUserState).filter_by(user_id=crew.id).count() == 0


def test_예전에_쌓인_알림도_목록_배지_다시띄우기에_안_보인다(client, db):
    crew = mk_user("mute_c4", "시공4", role="STAFF", team="CONSTRUCTION")
    cs = mk_user("mute_cs2", "상담2", role="STAFF", team="CS")
    notif = mk_notification(target_type="ALL", is_urgent=True)
    _state(notif, crew)
    _state(notif, cs)
    cs_id = cs.id
    db_session.commit()

    login_user(client, crew)
    assert client.get("/erp/api/notifications/badge").get_json()["count"] == 0
    body = client.get("/erp/api/notifications").get_json()
    assert body["notifications"] == [] and body["unread_count"] == 0
    assert client.get("/erp/api/notifications/pending-urgent").get_json()["data"]["items"] == []
    assert client.get("/erp/api/notifications/pending-interrupts").get_json()["data"]["items"] == []

    login_by_user_id(client, cs_id)  # 대조군: 같은 알림이 상담팀에는 보인다
    assert client.get("/erp/api/notifications/badge").get_json()["count"] == 1
    assert len(client.get("/erp/api/notifications").get_json()["notifications"]) == 1
    assert len(client.get("/erp/api/notifications/pending-urgent").get_json()["data"]["items"]) == 1


def test_긴급_호출_대상에서_빠지고_직접_불러도_막힌다(client, db):
    caller = mk_user("mute_caller", "호출자", role="ADMIN", team="CS")
    crew = mk_user("mute_c5", "시공5", role="STAFF", team="CONSTRUCTION")
    other = mk_user("mute_other", "생산", role="STAFF", team="PRODUCTION")
    crew_id, other_id = crew.id, other.id
    db_session.commit()
    login_user(client, caller)
    ids = {t["id"] for t in client.get("/erp/api/urgent-targets").get_json()["targets"]}
    assert other_id in ids and crew_id not in ids
    resp = client.post("/erp/api/urgent-call", json={"target_user_ids": [crew_id], "message": "확인"},
                       headers=WRITE_HEADERS)
    assert resp.status_code == 422, resp.get_json()
    assert "시공팀은 알림을 받지 않아" in resp.get_json()["message"]
    assert db_session.query(Notification).filter_by(target_user_id=crew_id).count() == 0


def test_푸시와_실시간_방도_시공팀을_거른다():
    push = (ROOT / "foms/services/notifications/push_sender.py").read_text(encoding="utf-8")
    assert "muted = muted_user_ids(db, (s.user_id for s in states))" in push
    rt = (ROOT / "foms/services/notifications/realtime_notifications.py").read_text(encoding="utf-8")
    assert "if not is_notification_muted(user):" in rt and "join_room(user_room(user_id))" in rt
