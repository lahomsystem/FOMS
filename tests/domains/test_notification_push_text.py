"""폰 잠금 화면 글 · 겹침 거르기 · 꼬리표 시험 — 설계서 2026-12-17-notification-text-and-link §4 · §5.

4-1 표의 글은 글자 그대로 맞춰 본다. 이 표와 다르게 고치려면 설계서부터 바꾼다.
"""
import datetime
import sys
import types
from types import SimpleNamespace

import pytest

from db import db_session
from foms.services.notifications import push_text
from foms.services.notifications.facts import make_facts
from foms.services.notifications.push_overlap import PUSH_OVERLAP_SKIPPED
from foms.services.notifications.push_sender import (
    _DEFAULT_P1_TYPES,
    _build_payload,
    send_push_for_notification,
)
from foms.services.notifications.type_catalog import DEFAULT_P1_TYPES, overlap_slot
from models import (
    Notification,
    NotificationDeliveryStatus,
    NotificationEvent,
    NotificationPushSubscription,
    NotificationRecipientSource,
    NotificationUserState,
    Order,
)
from tests.support.db_fixture import db  # noqa: F401
from tests.support.users import create_user
from foms.services.notifications.link_target import open_target


def _n(ntype, *, title="", facts=None, urgent=False, order_id=5904, nid=1, team=None):
    return SimpleNamespace(
        id=nid, notification_type=ntype, title=title, message="현장 주소 서울시 강남구 메모", facts=facts,
        is_urgent=urgent, order_id=order_id, target_team=team, created_at=None,
    )


def _text(ntype, name="한정훈", oid=5904, **kw):
    payload = _build_payload(_n(ntype, order_id=oid, **kw), name)
    return payload["title"], payload["body"]


# 표 4-1 — (종류, 제목 앞머리, 사실 칸, 기대 제목, 기대 본문)
def _prod(label):
    return f"[생산] {label} — 한정훈 #5904 서울시 강남구 비밀로 1"


TABLE = [
    ("PRODUCTION_ORDER_CHANGED", "", make_facts("drawing_hotfix", sheets=[2]), "한정훈", 5904,
     "도면 바뀜", "한정훈 #5904 · 도면 2번이 바뀌었습니다. 새 도면으로 작업해 주세요"),
    ("PRODUCTION_ORDER_CHANGED", "", make_facts("construction_date", date_from="2026-12-16", date_to="2026-12-18"),
     "한정훈", 5904, "시공일 변경", "한정훈 #5904 · 12/16 → 12/18"),
    ("PRODUCTION_ORDER_CHANGED", "", make_facts("drawing_resent"), "한정훈", 5904,
     "도면 다시 옴", "한정훈 #5904 · 생산 중인 주문에 새 도면이 왔습니다"),
    ("PRODUCTION_ORDER_CHANGED", "", make_facts("drawing_revision_requested"), "한정훈", 5904,
     "도면 수정 중", "한정훈 #5904 · 도면을 고치고 있습니다. 새 도면을 기다려 주세요"),
    ("PRODUCTION_ORDER_CHANGED", "", make_facts("item_cancelled", count=1), "한정훈", 5904,
     "품목 취소", "한정훈 #5904 · 제품 1개가 취소됐습니다"),
    ("PRODUCTION_ORDER_CHANGED", "", make_facts("order_cancelled"), "한정훈", 5904,
     "주문 취소", "한정훈 #5904 · 주문이 취소됐습니다. 작업을 멈춰 주세요"),
    ("DRAWING_TRANSFERRED", "도면 전달됨", make_facts("drawing_transferred"), "구은채", 6412,
     "도면 도착", "구은채 #6412 · 도면이 왔습니다. 확인해 주세요"),
    ("DRAWING_TRANSFERRED", "도면 전달됨", make_facts("drawing_transferred_revised"), "구은채", 6412,
     "도면 도착", "구은채 #6412 · 고친 도면이 왔습니다. 확인해 주세요"),
    ("DRAWING_TRANSFERRED", "도면 바로 반영됨", make_facts("drawing_hotfix", sheets=[2]), "구은채", 6412,
     "도면 바로 반영", "구은채 #6412 · 도면 2번을 고쳐 반영했습니다. 확인할 필요 없습니다"),
    ("DRAWING_TRANSFERRED", "도면 전달됨", make_facts("drawing_transferred", source_type="PARTNER_ORDER"), "구은채", 6412,
     "협력사에 도면 보냄", "구은채 #6412 · 협력사가 확인합니다"),
    ("REGIONAL_SHARE_ASK", "", make_facts("regional_share_ask"), "구은채", 6412,
     "지방 도면 확인", "구은채 #6412 · 고친 도면을 고객에게 다시 보낼지 정해 주세요"),
    ("REGIONAL_SHARE_ASK", "", make_facts("regional_share_failed"), "구은채", 6412,
     "도면 못 보냄", "구은채 #6412 · 고객에게 도면을 못 보냈습니다. 다시 보내 주세요"),
    ("URGENT_ESCALATION", "", make_facts("escalated", owner_name="홍길동", minutes=15), "강미라", 6293,
     "긴급 미확인", "강미라 #6293 · 홍길동 님이 긴급 알림을 15분째 확인하지 않았습니다"),
    ("NAVER_ORDER_CLAIMED", "", None, "강미라", 6293,
     "네이버 취소 · 반품", "강미라 #6293 · 네이버에서 취소 · 반품 상태가 바뀌었습니다. 눌러서 확인해 주세요"),
    # 12-18 판정: 반품 요청 · 반품 완료 · 직권취소도 '취소 요청'으로 뜨던 것 — 제목의 실제 상태로.
    ("NAVER_ORDER_CLAIMED", "네이버 반품 요청 — 김연택 · 실측 전", None, "김연택", 6293,
     "네이버 반품 요청", "김연택 #6293 · 네이버에서 반품 요청 상태로 바뀌었습니다. 눌러서 확인해 주세요"),
    ("NAVER_ORDER_CLAIMED", "네이버 직권취소 완료 — 박한솔", None, "", None,
     "네이버 직권취소 완료", "네이버에서 직권취소 완료 상태로 바뀌었습니다. 눌러서 확인해 주세요"),
    ("NAVER_ORDER_CLAIMED", "네이버 취소 요청", None, "강미라", 6293,
     "네이버 취소 요청", "강미라 #6293 · 네이버에서 취소 요청 상태로 바뀌었습니다. 눌러서 확인해 주세요"),
    ("ERP_ORDER_CHANGED", "", make_facts("order_content_changed", fields=["치수", "색상"]), "구은채", 6412,
     "주문 내용 변경", "구은채 #6412 · 치수 · 색상이 바뀌었습니다. 도면을 확인해 주세요"),
    ("SHIPMENT_ORDER_CHANGED", "", make_facts("shipment_date_changed", date_from="2026-12-16", date_to="2026-12-18"),
     "한정훈", 5904, "시공일 변경", "한정훈 #5904 · 12/16 → 12/18"),
    ("DRAWING_REVISION", "", None, "구은채", 6412, "도면 수정 요청", "구은채 #6412 · 수정 요청이 들어왔습니다"),
    ("DRAWING_TRANSFER_CANCELLED", "", None, "구은채", 6412,
     "도면 전달 취소", "구은채 #6412 · 도면팀이 전달을 취소했습니다. 받은 도면은 쓰지 마세요"),
    ("DRAWING_FILE_REMOVED", "", {"sheets": [2]}, "구은채", 6412, "도면 한 장 빠짐", "구은채 #6412 · 도면 2번이 빠졌습니다"),
    ("DRAWING_CUSTOMER_CONFIRMED", "", None, "구은채", 6412,
     "고객컨펌 완료", "구은채 #6412 · 최종 도면을 올리고 생산으로 넘겨 주세요"),
    ("DRAWING_HANDED_TO_PRODUCTION", "", None, "구은채", 6412,
     "생산으로 넘어감", "구은채 #6412 · 최종 도면이 올라가 생산으로 넘어갔습니다"),
    ("DRAWING_HANDOFF_DUE", "", {"date": "2026-12-18"}, "구은채", 6412,
     "생산 안 넘김", "구은채 #6412 · 시공일이 12/18인데 아직 생산으로 안 넘겼습니다"),
    ("DRAFT_SENT_NOT_REGISTERED", "", None, "", None,
     "주문 등록 안 됨", "쓰던 주문이 등록되지 않았습니다. 이어서 등록해 주세요"),
]


@pytest.mark.parametrize("ntype,title,facts,name,oid,want_title,want_body", TABLE)
def test_table_texts_are_exact(ntype, title, facts, name, oid, want_title, want_body):
    got = _text(ntype, name=name, oid=oid, title=title, facts=facts)
    assert got == (want_title, want_body)


def test_urgent_call_and_naver_expiry_texts():
    got = _text("URGENT_MENTION", name="강미라", oid=6293, urgent=True,
                facts=make_facts("urgent_call", actor_name="홍길동"))
    assert got == ("긴급 호출", "강미라 #6293 · 홍길동 님이 불렀습니다")
    got = _text("NAVER_APP_EXPIRY", name="", oid=None, urgent=True, facts={"count": 3})
    assert got == ("네이버 인증 만료", "3일 뒤 만료됩니다. 다시 인증해 주세요")


def test_old_notifications_without_facts_still_get_new_text_from_title_head():
    """사실 칸이 비어 있는 옛 생산 변경 알림은 제목 앞머리 종류로 4-1 제목을 고르고 사실은 뺀다."""
    got = _text("PRODUCTION_ORDER_CHANGED", title=_prod("시공일 변경"), facts=None)
    assert got[0] == "시공일 변경" and got[1].startswith("한정훈 #5904 · ")
    assert "강남" not in got[1] and "비밀로" not in got[1]
    assert _text("PRODUCTION_ORDER_CHANGED", title=_prod("도면 바뀜"))[0] == "도면 바뀜"
    assert _text("PRODUCTION_ORDER_CHANGED", title=_prod("도면 변경"))[0] == "도면 다시 옴"
    assert _text("PRODUCTION_ORDER_CHANGED", title=_prod("품목 취소"))[0] == "품목 취소"
    assert _text("PRODUCTION_ORDER_CHANGED", title=_prod("주문 취소"))[0] == "주문 취소"
    # 도면 전달 · 지방 도면 묻기도 제목 앞머리로 가른다.
    assert _text("DRAWING_TRANSFERRED", title="도면 바로 반영됨", oid=6412)[0] == "도면 바로 반영"
    got = _text("REGIONAL_SHARE_ASK", title="고객에게 도면을 못 보냈습니다 · 구은채 서울시", oid=6412)
    assert got[0] == "도면 못 보냄"


def test_row_title_and_message_never_reach_the_phone_text():
    for ntype, title, facts, name, oid, _t, _b in TABLE:
        text = " ".join(_text(ntype, name=name, oid=oid, title=title + " 서울시 강남구 비밀로 1", facts=facts))
        assert "강남" not in text and "비밀로" not in text and "메모" not in text, ntype


def test_no_listed_type_falls_to_the_default_text():
    """목록에 있는 종류가 "새 알림 / 확인이 필요한 새 알림이 있습니다." 로 나가면 안 된다 — 이름 · 주문 있음과 없음 모두."""
    for ntype in sorted(DEFAULT_P1_TYPES | {"URGENT_MENTION"}):
        for name, oid in (("한정훈", 5904), ("", 5904), ("", None)):
            urgent = ntype == "URGENT_MENTION"
            payload = _build_payload(_n(ntype, order_id=oid, urgent=urgent, title="", nid=9), name)
            assert payload["title"] != "새 알림", (ntype, name, oid)
            assert "확인이 필요한 새 알림이 있습니다" not in payload["body"], (ntype, name, oid)


def test_quest_assigned_is_gone():
    assert "QUEST_ASSIGNED" not in DEFAULT_P1_TYPES and "QUEST_ASSIGNED" not in _DEFAULT_P1_TYPES
    assert push_text.generic_title(False, "QUEST_ASSIGNED") == "새 알림"


def test_floor_alarm_text_stays_the_old_urgent_text():
    payload = _build_payload(_n("PRODUCTION_FLOOR_STOP_DRAWING", urgent=True), "한정훈")
    assert payload["title"] == "긴급 알림 · 한정훈"
    assert payload["body"] == "주문 #5904 (한정훈) 긴급 확인이 필요한 알림이 있습니다."
    payload = _build_payload(_n("PRODUCTION_FLOOR_NEW_GIVEN", urgent=True, order_id=None), "")
    assert (payload["title"], payload["body"]) == ("긴급 알림", "긴급 확인이 필요한 알림이 있습니다.")


def test_phone_payload_opens_one_path_and_has_no_dead_default():
    payload = _build_payload(_n("DRAWING_TRANSFERRED", nid=77, title="도면 전달됨"), "구은채")
    assert payload["data"]["deep_link"] == "/erp/notifications/77/open"
    payload = _build_payload(_n("PARTNER_DRAWING_READY", nid=78), "")
    assert payload["data"]["deep_link"] == "/partner/orders/5904"
    from foms.services.notifications import push_sender
    assert push_sender._test_payload()["data"]["deep_link"] == "/erp/dashboard"
    assert open_target(_n("HAUD_CONSULT_MESSAGE", order_id=None), None, None, phone=True).url != "/erp"


def test_tag_and_renotify_by_group():
    drawing = _build_payload(_n("DRAWING_TRANSFERRED", title="도면 전달됨", facts=make_facts("drawing_transferred")), "a")
    asked = _build_payload(_n("REGIONAL_SHARE_ASK", facts=make_facts("regional_share_ask")), "a")
    prod_drawing = _build_payload(_n("PRODUCTION_ORDER_CHANGED", facts=make_facts("drawing_resent")), "a")
    prod_date = _build_payload(_n("PRODUCTION_ORDER_CHANGED", facts=make_facts("construction_date")), "a")
    hotfix = _build_payload(_n("PRODUCTION_ORDER_CHANGED", facts=make_facts("drawing_hotfix", sheets=[1])), "a")
    assert drawing["tag"] == asked["tag"] == "foms-o5904-drawing"
    assert prod_drawing["tag"] == prod_date["tag"] == "foms-o5904-production"
    assert "renotify" not in drawing and "renotify" not in prod_drawing and "renotify" not in prod_date
    assert asked["renotify"] is True and hotfix["renotify"] is True
    cancel = _build_payload(_n("PRODUCTION_ORDER_CHANGED", facts=make_facts("order_cancelled")), "a")
    assert cancel["renotify"] is True
    urgent = _build_payload(_n("URGENT_MENTION", urgent=True, nid=5), "a")
    assert urgent["tag"] == "foms-urgent-5" and urgent["renotify"] is True


def test_production_changes_in_two_minutes_are_joined_in_body():
    notif = _n("PRODUCTION_ORDER_CHANGED", facts=make_facts("drawing_hotfix", sheets=[2]))
    got = _build_payload(notif, "한정훈", production_phrases=["시공일 12/16 → 12/18", "도면 2번 바뀜"])
    assert got["body"] == "한정훈 #5904 · 시공일 12/16 → 12/18 · 도면 2번 바뀜"
    got = _build_payload(notif, "한정훈", production_phrases=["도면 다시 옴", "시공일 12/16 → 12/18", "도면 2번 바뀜"])
    assert got["body"] == "한정훈 #5904 · 시공일 12/16 → 12/18 · 도면 2번 바뀜 · 외 1건"


def test_overlap_slots():
    assert overlap_slot("DRAWING_TRANSFERRED", "도면 전달됨", {}) == ("drawing", 2)
    assert overlap_slot("PRODUCTION_ORDER_CHANGED", "", {"kind": "drawing_hotfix"}) == ("drawing", 3)
    assert overlap_slot("PRODUCTION_ORDER_CHANGED", "", {"kind": "construction_date"}) == ("date", 2)
    assert overlap_slot("PRODUCTION_ORDER_CHANGED", "", {"kind": "order_cancelled"}) is None
    assert overlap_slot("PRODUCTION_FLOOR_STOP_DATE", "", {}) == ("date", 0)
    assert overlap_slot("DRAWING_REVISION", "", {}) is None


# ---------------------------------------------------------------------------
# 겹침 거르기 — 실제 DB(보내는 함수까지)
# ---------------------------------------------------------------------------

class _Recorder:
    def __init__(self):
        self.calls = []

    def __call__(self, subscription_info, data, **kwargs):
        self.calls.append((subscription_info["endpoint"], data))


@pytest.fixture
def pushed(monkeypatch):
    monkeypatch.setenv("FOMS_WEB_PUSH_ENABLED", "1")
    rec = _Recorder()
    mod = types.ModuleType("pywebpush")
    mod.webpush = rec
    mod.WebPushException = type("WebPushException", (Exception,), {})
    monkeypatch.setitem(sys.modules, "pywebpush", mod)
    return rec


_NOW = datetime.datetime(2026, 12, 17, 9, 0, 0)


def _user(name):
    user = create_user(name, "A", password="x", hash_password=False, commit=False, role="VIEWER")
    db_session.add(NotificationPushSubscription(
        user_id=user.id, endpoint=f"https://fcm.example/{name}", p256dh="p", auth="a"))
    db_session.flush()
    return user


def _order(customer="구은채"):
    order = Order(received_date="2026-12-17", customer_name=customer, phone="010-0000-0000",
                  address="서울시 강남구 비밀로 1", product="붙박이장",
                  structured_data={"parties": {"customer": {"name": customer}}})
    db_session.add(order)
    db_session.flush()
    return order


def _notify(order, ntype, users, *, facts=None, title="", urgent=False, seconds=0, team=None):
    notif = Notification(
        notification_type=ntype, target_type="ORDER", order_id=order.id, title=title or ntype, message="메모",
        is_urgent=urgent, facts=facts, target_team=team, created_at=_NOW + datetime.timedelta(seconds=seconds))
    db_session.add(notif)
    db_session.flush()
    for user in users:
        db_session.add(NotificationUserState(
            notification_id=notif.id, user_id=user.id, recipient_source=NotificationRecipientSource.TARGET_USER,
            last_delivery_status=NotificationDeliveryStatus.PENDING))
    db_session.flush()
    return notif


def _skips(notif_id):
    return db_session.query(NotificationEvent).filter_by(
        notification_id=notif_id, event_type=PUSH_OVERLAP_SKIPPED).all()


def test_drawing_transfer_then_production_drawing_change_pushes_once(db, pushed):
    user, order = _user("ov_a"), _order()
    first = _notify(order, "DRAWING_TRANSFERRED", [user], title="도면 전달됨", facts=make_facts("drawing_transferred"))
    second = _notify(order, "PRODUCTION_ORDER_CHANGED", [user], facts=make_facts("drawing_resent"), seconds=20, team="PRODUCTION")
    assert send_push_for_notification(first.id, db=db)["sent"] == 1
    result = send_push_for_notification(second.id, db=db)
    assert result["sent"] == 0 and result["reason"] == "overlapped"
    assert len(pushed.calls) == 1
    events = _skips(second.id)
    assert len(events) == 1 and events[0].channel == "webpush" and events[0].recipient_user_id == user.id
    assert events[0].metadata_json == {"reason": "overlap", "overlapped_with": first.id}


def test_earlier_arrival_of_the_later_ranked_still_skips_when_both_rows_exist(db, pushed):
    user, order = _user("ov_b"), _order()
    prod = _notify(order, "PRODUCTION_ORDER_CHANGED", [user], facts=make_facts("drawing_resent"), team="PRODUCTION")
    transfer = _notify(order, "DRAWING_TRANSFERRED", [user], title="도면 전달됨", seconds=30,
                       facts=make_facts("drawing_transferred"))
    assert send_push_for_notification(prod.id, db=db)["sent"] == 0  # 앞선 순서(도면 전달)가 이미 있다
    assert send_push_for_notification(transfer.id, db=db)["sent"] == 1


@pytest.mark.parametrize("case", ["other_order", "outside_2min", "other_group", "other_user"])
def test_negative_controls_send_both(db, pushed, case):
    user, other_user, order = _user("neg_a"), _user("neg_b"), _order()
    first = _notify(order, "DRAWING_TRANSFERRED", [user], title="도면 전달됨", facts=make_facts("drawing_transferred"))
    if case == "other_order":
        second = _notify(_order("한정훈"), "PRODUCTION_ORDER_CHANGED", [user], facts=make_facts("drawing_resent"), seconds=20)
    elif case == "outside_2min":
        second = _notify(order, "PRODUCTION_ORDER_CHANGED", [user], facts=make_facts("drawing_resent"), seconds=121)
    elif case == "other_group":
        second = _notify(order, "PRODUCTION_ORDER_CHANGED", [user], facts=make_facts("construction_date"), seconds=20)
    else:
        second = _notify(order, "PRODUCTION_ORDER_CHANGED", [other_user], facts=make_facts("drawing_resent"), seconds=20)
    assert send_push_for_notification(first.id, db=db)["sent"] == 1
    assert send_push_for_notification(second.id, db=db)["sent"] == 1
    assert len(pushed.calls) == 2 and not _skips(second.id)


def test_urgent_always_sends_and_blocks_same_group_non_urgent(db, pushed):
    user, order = _user("urg_a"), _order()
    stop = _notify(order, "PRODUCTION_FLOOR_STOP_DRAWING", [user], urgent=True)
    prod = _notify(order, "PRODUCTION_ORDER_CHANGED", [user], facts=make_facts("drawing_resent"), seconds=10)
    other = _notify(order, "DRAWING_REVISION", [user], seconds=10)  # 묶음 없는 종류는 막지 않는다
    assert send_push_for_notification(stop.id, db=db)["sent"] == 1
    assert send_push_for_notification(prod.id, db=db)["sent"] == 0
    assert send_push_for_notification(other.id, db=db)["sent"] == 1
    # 긴급은 앞에 무엇이 있어도 보낸다.
    again = _notify(order, "PRODUCTION_FLOOR_STOP_DRAWING", [user], urgent=True, seconds=20)
    assert send_push_for_notification(again.id, db=db)["sent"] == 1


def test_hotfix_transfer_is_list_only_and_two_hotfixes_in_production_both_send(db, pushed):
    user, order = _user("hot_a"), _order()
    transfer = _notify(order, "DRAWING_TRANSFERRED", [user], title="도면 바로 반영됨", facts=make_facts("drawing_hotfix", sheets=[2]))
    first = _notify(order, "PRODUCTION_ORDER_CHANGED", [user], facts=make_facts("drawing_hotfix", sheets=[2]), seconds=5)
    second = _notify(order, "PRODUCTION_ORDER_CHANGED", [user], facts=make_facts("drawing_hotfix", sheets=[3]), seconds=30)
    assert send_push_for_notification(transfer.id, db=db)["reason"] == "list_only"
    assert not pushed.calls
    assert send_push_for_notification(first.id, db=db)["sent"] == 1  # 바로 반영 도면 전달은 폰에 안 닿았으니 앞선 알림이 아니다
    assert send_push_for_notification(second.id, db=db)["sent"] == 1  # 같은 순서끼리는 막지 않는다
    assert len(pushed.calls) == 2


def test_earlier_failed_or_non_push_notice_does_not_swallow_the_later(db, pushed, monkeypatch):
    """앞선 알림이 이 사람 폰에 못 나갔거나(실패 · 큐 장애) 폰 알림 대상이 아니면 뒤 알림을 버리지 않는다(검토 지적 2026-12-17)."""
    user, order = _user("ov_fail"), _order()
    first = _notify(order, "DRAWING_TRANSFERRED", [user], title="도면 전달됨", facts=make_facts("drawing_transferred"))
    state = db_session.query(NotificationUserState).filter_by(notification_id=first.id).one()
    state.last_delivery_status = NotificationDeliveryStatus.PUSH_FAILED
    db_session.flush()
    second = _notify(order, "PRODUCTION_ORDER_CHANGED", [user], facts=make_facts("drawing_resent"), seconds=20)
    assert send_push_for_notification(second.id, db=db)["sent"] == 1 and not _skips(second.id)

    # 환경변수로 도면 전달을 폰 알림에서 뺀 경우 — 앞선 도면 전달은 폰에 안 닿았다.
    monkeypatch.setenv("FOMS_PUSH_P1_TYPES", "PRODUCTION_ORDER_CHANGED")
    user2, order2 = _user("ov_nopush"), _order("한정훈")
    _notify(order2, "DRAWING_TRANSFERRED", [user2], title="도면 전달됨", facts=make_facts("drawing_transferred"))
    later = _notify(order2, "PRODUCTION_ORDER_CHANGED", [user2], facts=make_facts("drawing_resent"), seconds=20)
    assert send_push_for_notification(later.id, db=db)["sent"] == 1


def test_overlap_skip_is_recorded_once_on_retry(db, pushed):
    user, order = _user("ov_retry"), _order()
    first = _notify(order, "DRAWING_TRANSFERRED", [user], title="도면 전달됨", facts=make_facts("drawing_transferred"))
    second = _notify(order, "PRODUCTION_ORDER_CHANGED", [user], facts=make_facts("drawing_resent"), seconds=20)
    assert send_push_for_notification(first.id, db=db)["sent"] == 1
    for _ in range(2):  # outbox 재시도로 두 번 와도
        assert send_push_for_notification(second.id, db=db)["sent"] == 0
    assert len(_skips(second.id)) == 1


# ── 관리자 공지 · 상담 메모 글(사장님 결정 2026-12-18) ───────────────────────────


def _announce(ntype, *, sender="김대수", title="내일 휴무 안내", order_id=None, urgent=False):
    note = _n(ntype, title=title, order_id=order_id, urgent=urgent)
    note.message = "공지 본문 서울시 강남구 010-1234-5678"
    note.created_by_name = sender
    payload = _build_payload(note, "한정훈" if order_id else "")
    return payload


def test_announcement_text_is_sender_and_title_only():
    payload = _announce("ANNOUNCEMENT")
    assert (payload["title"], payload["body"]) == ("공지 · 김대수", "내일 휴무 안내")
    assert "010-1234" not in payload["body"] and "강남구" not in payload["body"]
    assert payload["tag"] == "foms-announce-1"


def test_urgent_announcement_keeps_its_own_text():
    payload = _announce("URGENT_ANNOUNCEMENT", urgent=True)
    assert (payload["title"], payload["body"]) == ("긴급 공지 · 김대수", "내일 휴무 안내")
    assert payload["tag"] == "foms-urgent-1" and payload["requireInteraction"] is True


def test_announcement_with_order_gets_customer_head():
    payload = _announce("ANNOUNCEMENT", order_id=5904)
    assert payload["title"] == "공지 · 김대수"
    assert payload["body"] == "한정훈 #5904 · 내일 휴무 안내"


def test_announcement_without_sender_or_long_title():
    payload = _announce("ANNOUNCEMENT", sender="")
    assert payload["title"] == "공지"
    assert _announce("URGENT_ANNOUNCEMENT", sender=None, urgent=True)["title"] == "긴급 공지"
    long_body = _announce("ANNOUNCEMENT", title="가" * 60)["body"]
    assert len(long_body) == push_text.ANNOUNCEMENT_TITLE_MAX and long_body.endswith("…")


def test_announcement_row_without_created_by_name_still_builds():
    payload = _build_payload(_n("ANNOUNCEMENT", title="제목", order_id=None), "")
    assert payload["title"] == "공지" and payload["body"] == "제목"


@pytest.mark.parametrize("ntype, body", [
    ("CS_MEMO_PUBLIC", "AI 초안 메모가 손님에게 보였을 수 있어 초안을 껐습니다. 눌러서 확인해 주세요"),
    ("CS_MEMO_UNVERIFIED", "AI 초안 메모가 비공개인지 확인하지 못해 '저장만'으로 바꿨습니다. 눌러서 확인해 주세요"),
])
def test_cs_memo_alert_text(ntype, body):
    assert _text(ntype, name="", oid=None) == ("상담 메모 확인", body)


def test_cs_memo_types_match_the_alert_names():
    from foms.services.cs_agent import drafting_post as dp

    assert {dp.NOTIFY_MEMO_PUBLIC, dp.NOTIFY_MEMO_UNVERIFIED} == {"CS_MEMO_PUBLIC", "CS_MEMO_UNVERIFIED"}
    assert all("습니다" in alert[1] for alert in dp._ALERTS.values())
