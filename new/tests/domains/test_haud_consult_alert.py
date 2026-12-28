"""하우드 상담 새 글 ERP 알림 — 대상 판정 · 30분 중복 방지 · 받는 사람 · 실패 격리."""

import datetime as dt

import pytest

from db import db_session
from foms.api.notifications import _resolve_notification_deep_link
from tests.support import channel_inbound_paths as channel_inbound
from foms.services.cs_agent.report import DESK_CHAT_URL
from foms.services.notifications import haud_consult_alert as hca
from foms.services.notifications import push_sender
from foms.services.notifications.regional_missing_alert import eligible_recipient_ids
from models import (
    ChannelInboundEventLog, Notification, NotificationEvent, NotificationUserState, Order, OrderEvent, User,
)
from foms.services.notifications.link_target import open_target

NOW = dt.datetime(2026, 12, 14, 3, 0, 0)
CHAT = "uc-haud-1"
CHANNEL = "ch-haud"
BODY = {"type": "message"}


def _order(orderer: str = "하우드", **overrides) -> Order:
    """상담방에 이어질 가상 주문(기본: 지방 · 하우드 · 활성)."""
    fields = dict(
        received_date="2026-12-01", customer_name="임다슬", phone="010-0000-0000", product="주방가구",
        address="부산 해운대구", status="RECEIVED", is_regional=True, is_erp_order=True,
        structured_data={"parties": {"customer": {"name": "임다슬"}, "orderer": {"name": orderer}}},
    )
    order = Order(**(fields | overrides))
    db_session.add(order)
    db_session.flush()
    return order


def _link(order: Order, chat: str = CHAT, status: str = "sent") -> None:
    """그 주문과 상담방을 이은 '문서 받기' 전달 기록."""
    db_session.add(OrderEvent(order_id=order.id, event_type="SHARE_CONSULT_DELIVERED",
                              payload={"user_chat_id": chat, "status": status}))
    db_session.flush()


def _user(username: str, role: str, team: str = "CS", *, active: bool = True) -> User:
    user = User(username=username, name=username, password="unused", role=role, team=team, is_active=active)
    db_session.add(user)
    db_session.flush()
    return user


def _message(text: str = "설치 일정이 언제인가요?", *, chat: str = CHAT, person: str = "user",
             chat_type: str = "userChat") -> dict:
    return {"type": "message", "entity": {
        "chatType": chat_type, "chatId": chat, "personType": person, "channelId": CHANNEL,
        "personId": "u-1", "plainText": text}}


@pytest.fixture(autouse=True)
def pushed(monkeypatch) -> list:
    """폰 푸시 넣기를 가로채 넣은 알림 번호를 모은다(실제 큐에 넣지 않는다)."""
    calls: list = []
    monkeypatch.setattr(push_sender, "enqueue_push_for_notification",
                        lambda nid, db=None: calls.append(int(nid)) or {"enqueued": True})
    return calls


@pytest.fixture
def staff(app):
    """받는 사람(CS · 관리자)과 못 받는 사람(영업 · 열람 · 비활성)."""
    admin = _user("haud-admin", "ADMIN", "")
    cs = _user("haud-cs", "STAFF")
    _user("haud-sales", "STAFF", "SALES")
    _user("haud-viewer", "VIEWER")
    _user("haud-inactive", "STAFF", active=False)
    db_session.commit()
    return {admin.id, cs.id}


@pytest.fixture
def linked(staff):
    """이어진 지방 · 하우드 주문 하나."""
    order = _order()
    _link(order)
    db_session.commit()
    return order


def _alert(payload: dict, now: dt.datetime = NOW) -> list:
    alerts = hca.build_haud_consult_alerts(db_session, payload, now=now)
    db_session.commit()
    return alerts


def test_alert_goes_to_every_recipient_once(linked, staff) -> None:
    """수신자마다 알림 1건 — 제목 · 내용 · 주소가 정해진 대로다."""
    assert staff == eligible_recipient_ids(db_session)
    alerts = _alert(_message())
    assert {a.user_id for a in alerts} == staff and len(alerts) == 2
    url = DESK_CHAT_URL.format(channel_id=CHANNEL, chat_id=CHAT)
    notes = db_session.query(Notification).filter_by(notification_type=hca.NOTIFICATION_TYPE).all()
    assert len(notes) == 2 and {n.target_user_id for n in notes} == staff
    for note in notes:
        assert note.title == "하우드 상담 새 글"
        assert note.message.splitlines()[0] == f"주문 {linked.id} 임다슬 고객이 하우드 채널톡에 글을 남겼습니다"
        assert hca.desk_link_from_message(note.message) == url
        assert _resolve_notification_deep_link(note, None)["deep_link_url"] == url
    assert all(a.socket_payload()["deep_link_url"] == url and a.socket_payload()["notice"] for a in alerts)
    assert db_session.query(NotificationUserState).count() == db_session.query(NotificationEvent).count() == 2


def test_partial_delivery_also_links_the_chat(staff) -> None:
    order = _order()
    _link(order, status="partial")
    db_session.commit()
    assert len(_alert(_message())) == 2


def test_thirty_minute_cooldown_per_chat(linked, staff) -> None:
    """30분 안 두 번째 글은 알리지 않고, 30분이 지나면 다시 알린다. 다른 상담방은 따로 센다."""
    assert len(_alert(_message(), NOW)) == 2
    assert _alert(_message("또 남깁니다"), NOW + dt.timedelta(minutes=29, seconds=59)) == []
    assert db_session.query(Notification).count() == 2
    assert len(_alert(_message(), NOW + dt.timedelta(minutes=30, seconds=1))) == 2
    assert db_session.query(Notification).count() == 4
    assert db_session.query(OrderEvent).filter_by(event_type=hca.EVENT_TYPE).count() == 2
    other = _order()
    _link(other, chat="uc-other")
    db_session.commit()
    assert len(_alert(_message(chat="uc-other"), NOW + dt.timedelta(minutes=30, seconds=2))) == 2


def _no_alert(payload: dict) -> None:
    assert _alert(payload) == []
    assert db_session.query(Notification).count() == 0
    assert db_session.query(OrderEvent).filter_by(event_type=hca.EVENT_TYPE).count() == 0


def test_lahom_order_is_skipped(staff) -> None:
    _link(_order("라홈"))
    db_session.commit()
    _no_alert(_message())


def test_non_regional_order_is_skipped(staff) -> None:
    _link(_order(is_regional=False))
    db_session.commit()
    _no_alert(_message())


def test_partner_order_is_skipped(staff) -> None:
    _link(_order(structured_data={"parties": {"customer": {"name": "임다슬"}, "orderer": {"name": "하우드"}},
                                  "meta": {"partner": {"org_id": 1}}}, partner_org_id=1))
    db_session.commit()
    _no_alert(_message())


def test_deleted_order_is_skipped(staff) -> None:
    _link(_order(deleted_at=dt.datetime(2026, 12, 2)))
    db_session.commit()
    _no_alert(_message())


def test_unlinked_chat_is_skipped(linked) -> None:
    _no_alert(_message(chat="uc-nobody"))


def test_failed_delivery_does_not_link_the_chat(staff) -> None:
    order = _order()
    _link(order, status="failed")
    db_session.commit()
    _no_alert(_message())


@pytest.mark.parametrize("person", ["manager", "bot"])
def test_manager_and_bot_messages_are_skipped(linked, person) -> None:
    _no_alert(_message(person=person))


def test_group_chat_is_skipped(linked) -> None:
    _no_alert(_message(chat_type="group"))


def test_document_request_message_is_skipped(linked) -> None:
    """[문서 받기] 글(주문번호 + 확인코드)은 링크 보내기 흐름이 맡는다."""
    _no_alert(_message(f"문서 받기\n■ 주문번호: {linked.id}\n■ 확인코드: ABC234"))
    assert len(_alert(_message("주문번호만 적었어요 5"))) == 2  # 코드가 없으면 일반 글이다.


def _log(payload: dict, key: str = "evt-haud-1") -> int:
    log = ChannelInboundEventLog(dedupe_key=key, payload_hash="d" * 64, chat_type="message",
                                 source_chat_id=CHAT, status="received", raw_payload=payload)
    db_session.add(log)
    db_session.commit()
    return log.id


def _status(log_id: int) -> tuple:
    db_session.expire_all()
    saved = db_session.get(ChannelInboundEventLog, log_id)
    return saved.status, saved.error_reason


def test_worker_creates_alert_and_realtime(linked, staff, monkeypatch) -> None:
    """앱 안에서 불리면(웹 프로세스) 화면 쪽지도 보낸다."""
    sent = []
    monkeypatch.setattr(hca, "has_app_context", lambda: True)
    monkeypatch.setattr(hca, "emit_erp_notification_to_users",
                        lambda ids, payload=None: sent.append((list(ids), payload)) or len(ids))
    log_id = _log(_message())
    channel_inbound.process_inbound_job(log_id)
    assert _status(log_id) == ("user_chat_handled", "ignored_no_code")
    assert db_session.query(Notification).filter_by(notification_type=hca.NOTIFICATION_TYPE).count() == 2
    assert {ids[0] for ids, _ in sent} == staff
    assert all(p["notification_type"] == hca.NOTIFICATION_TYPE and p["notice"] for _, p in sent)


def test_alert_failure_keeps_user_chat_handled(linked, staff, monkeypatch) -> None:
    """알림 만들기가 터져도 웹훅 로그는 user_chat_handled 로 남고 알림은 하나도 새지 않는다."""
    def boom(*args, **kwargs):
        raise RuntimeError("알림 만들기 실패")
    monkeypatch.setattr(hca, "build_haud_consult_alerts", boom)
    log_id = _log(_message())
    channel_inbound.process_inbound_job(log_id)
    assert _status(log_id) == ("user_chat_handled", "ignored_no_code")
    assert db_session.query(Notification).count() == 0


def test_realtime_failure_keeps_alert_and_status(linked, staff, monkeypatch) -> None:
    """화면 쪽지만 실패하면 알림은 DB 에 남고 로그 상태도 그대로다."""
    monkeypatch.setattr(hca, "has_app_context", lambda: True)
    def boom(ids, payload=None):
        raise RuntimeError("소켓 없음")
    monkeypatch.setattr(hca, "emit_erp_notification_to_users", boom)
    log_id = _log(_message())
    channel_inbound.process_inbound_job(log_id)
    assert _status(log_id) == ("user_chat_handled", "ignored_no_code")
    assert db_session.query(Notification).filter_by(notification_type=hca.NOTIFICATION_TYPE).count() == 2


def test_worker_pushes_each_alert(linked, staff, pushed, monkeypatch) -> None:
    """알림마다 폰 푸시를 한 번씩 넣는다(사장님 답 "알림 종 + 앱 푸시")."""
    monkeypatch.setattr(hca, "emit_erp_notification_to_users", lambda ids, payload=None: len(ids))
    channel_inbound.process_inbound_job(_log(_message()))
    ids = {n.id for n in db_session.query(Notification).filter_by(notification_type=hca.NOTIFICATION_TYPE)}
    assert len(ids) == 2 and set(pushed) == ids


def test_no_app_context_skips_realtime_but_pushes(linked, staff, pushed, monkeypatch) -> None:
    """앱을 띄우지 않는 RQ 워커에서는 화면 쪽지를 건너뛰고(오류 기록 없이) 푸시만 넣는다."""
    sent, logged = [], []
    monkeypatch.setattr(hca, "has_app_context", lambda: False)
    monkeypatch.setattr(hca, "emit_erp_notification_to_users", lambda ids, payload=None: sent.append(ids))
    monkeypatch.setattr(hca, "log_handled_exception", lambda *a, **k: logged.append(a))
    channel_inbound.process_inbound_job(_log(_message()))
    assert len(pushed) == 2 and sent == [] and logged == []


def test_push_failure_keeps_alert(linked, staff, monkeypatch) -> None:
    """푸시 넣기가 터져도 알림은 DB 에 남는다."""
    def boom(nid, db=None):
        raise RuntimeError("큐 없음")
    monkeypatch.setattr(push_sender, "enqueue_push_for_notification", boom)
    monkeypatch.setattr(hca, "emit_erp_notification_to_users", lambda ids, payload=None: len(ids))
    log_id = _log(_message())
    channel_inbound.process_inbound_job(log_id)
    assert _status(log_id) == ("user_chat_handled", "ignored_no_code")
    assert db_session.query(Notification).filter_by(notification_type=hca.NOTIFICATION_TYPE).count() == 2


def test_push_sender_knows_haud_type() -> None:
    """push_sender 는 이 파일을 import 하지 못해 글자로 적었다 — 글자가 같아야 푸시가 나간다."""
    assert hca.NOTIFICATION_TYPE in push_sender._DEFAULT_P1_TYPES
    assert hca.NOTIFICATION_TYPE in push_sender._HIGH_URGENCY_TYPES


def test_push_opens_order_and_hides_customer_text() -> None:
    """푸시는 채널톡 주소 대신 주문 상세를 열고, 잠금 화면에 고객 글을 싣지 않는다."""
    url = DESK_CHAT_URL.format(channel_id=CHANNEL, chat_id=CHAT)
    note = Notification(order_id=None, notification_type=hca.NOTIFICATION_TYPE, target_type="USER",
                        title=hca.TITLE, message=f"주문 6416 임다슬 고객이 하우드 채널톡에 글을 남겼습니다\n[상담] {url}")
    assert open_target(note, None, None, phone=True).url == "/erp/orders/6416/mobile"  # 폰은 휴대폰 주문 화면
    assert open_target(note, None, None, phone=False).url.startswith("/edit/6416")
    note.message = "엉뚱한 글"
    assert open_target(note, None, None, phone=True).url == "/erp/dashboard"  # 옛 "/erp" 는 첫 화면 중간 이동이라 대시보드로 바로
    assert push_sender._generic_title(False, hca.NOTIFICATION_TYPE) == hca.TITLE
    assert "임다슬" not in push_sender._generic_body(False, hca.NOTIFICATION_TYPE)
