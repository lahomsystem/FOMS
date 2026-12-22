"""시공비 문의 알림 둘(설계서 2026-12-19-installer-pay-phone-dashboard §3.5).

* 문의(``INSTALLER_PAY_INQUIRY``): 켜진 회계팀 · 관리자에게만 화면 알림. 휴대폰 푸시는 안 나간다.
* 답(``INSTALLER_PAY_INQUIRY_ANSWERED``): 그 기사님 계정에 알림 + 푸시. 시공팀은 알림 목록이 막혀 있어도 푸시는 줄을 선다.
* 누르면 갈 곳은 사실 칸(달 · 기사님 열쇠 · 문의 번호)으로만 만든다.

이름 · 번호는 모두 지어낸 값이다. ``models.InstallerPayInquiry`` 대신 같은 칸을 가진 가짜 객체를 쓴다.
"""
from __future__ import annotations

import itertools
import json
import sys
import types
from types import SimpleNamespace

import pytest
from werkzeug.security import generate_password_hash

from db import db_session
from foms.services.notifications import push_sender
from foms.services.notifications.facts import FACT_KINDS, make_facts, safe_facts
from foms.services.notifications.installer_notice_text import (
    pay_answer_message,
    pay_inquiry_message,
    pay_inquiry_title,
    pay_inquiry_url,
)
from foms.services.notifications.installer_pay_inquiry_notice import notify_inquiry_answered, notify_inquiry_created
from foms.services.notifications.link_target import KNOWN_TYPES, notification_target
from foms.services.notifications.muted_teams import push_exempt
from foms.services.notifications.type_catalog import DEFAULT_P1_TYPES
from foms.services.installer_pay.settings import SETTINGS_KEY
from models import Notification, NotificationPushSubscription, NotificationUserState, SystemSetting, User
from tests.support.dashboard_cache_reset import reset_dashboard_cache as _reset_cache  # noqa: F401 — autouse fixture
from tests.support.session_login import login_user

ASK, ANSWERED = "INSTALLER_PAY_INQUIRY", "INSTALLER_PAY_INQUIRY_ANSWERED"
_seq = itertools.count(1)
CREW = "가짜박성호"


class _Recorder:
    def __init__(self):
        self.calls: list[dict] = []

    def __call__(self, subscription_info, data, **_kw):
        self.calls.append({"endpoint": subscription_info["endpoint"], "data": json.loads(data)})


@pytest.fixture
def phone(monkeypatch):
    """가짜 휴대폰 발송(웹푸시 스위치 켬). 줄 세우기는 받아 적기만 한다."""
    rec = _Recorder()
    mod = types.ModuleType("pywebpush")
    mod.webpush, mod.WebPushException = rec, type("WebPushException", (Exception,), {})
    monkeypatch.setitem(sys.modules, "pywebpush", mod)
    monkeypatch.setenv("FOMS_WEB_PUSH_ENABLED", "1")
    queued: list[int] = []
    monkeypatch.setattr(push_sender, "enqueue_push_for_notification", lambda nid, db=None: queued.append(nid) or {})
    return SimpleNamespace(rec=rec, queued=queued)


def _user(name: str, team: str, role: str = "STAFF", active: bool = True) -> User:
    user = User(username=f"ipay_{next(_seq)}", password=generate_password_hash("x"), role=role, team=team,
                name=name, is_active=active)
    db_session.add(user)
    db_session.commit()
    return user


def _sub(user: User) -> None:
    db_session.add(NotificationPushSubscription(user_id=user.id, endpoint=f"https://push.example/{user.id}",
                                                p256dh="p", auth="a"))
    db_session.commit()


def _phone_open(level: str = "all") -> None:
    """설정 ⑥ 기사님 폰에 보일 범위 — 처음 값은 안 보임이라 답 알림을 보려면 켜야 한다."""
    db_session.add(SystemSetting(setting_key=SETTINGS_KEY, setting_value={"workers": [], "phone_level": level}, version=1))
    db_session.commit()


def _inquiry(crew: User, **over) -> SimpleNamespace:
    base = dict(id=41, month="2026-12", worker_key=CREW, user_id=crew.id, reason="UNITS", message="", status="OPEN",
                line_ref={"day": "2026-12-16", "kind": "item", "order_id": 1039, "item_name": "붙박이장",
                          "amount": 180000},
                answer=None, answered_by=None)
    base.update(over)
    return SimpleNamespace(**base)


def _rows(ntype: str) -> list[Notification]:
    return db_session.query(Notification).filter_by(notification_type=ntype).order_by(Notification.id).all()


def _state_users(notif: Notification) -> set[int]:
    return {s.user_id for s in db_session.query(NotificationUserState).filter_by(notification_id=notif.id)}


# ── 글 · 주소 · 사실 칸 ─────────────────────────────────────────────────────────

def test_글은_정해진_꼴_그대로다() -> None:
    ref = {"day": "2026-12-16", "order_id": 1039, "item_name": "붙박이장", "amount": 180000}
    assert pay_inquiry_title("홍길동") == "시공비 문의 · 홍길동 기사님" and pay_inquiry_title("") == "시공비 문의"
    assert pay_inquiry_message(ref, "자수가 다릅니다") == "12/16 붙박이장 · 주문 1039 — 자수가 다릅니다"
    assert pay_inquiry_message(ref, "그 밖에 궁금합니다", "문 한 짝이 더 있어요") == \
        "12/16 붙박이장 · 주문 1039 — 그 밖에 궁금합니다 — 문 한 짝이 더 있어요"
    assert pay_inquiry_message({}, "") == "시공비 문의가 왔습니다"
    assert pay_answer_message(ref) == "12/16 붙박이장 — 회계팀 답을 확인해 주세요"
    assert pay_answer_message(None) == "회계팀 답을 확인해 주세요"
    assert "180000" not in pay_inquiry_message(ref, "자수가 다릅니다")  # 금액은 알림 글에 싣지 않는다


def test_주소는_사실_칸으로만_만든다() -> None:
    facts = make_facts("installer_pay_inquiry", link_id=41, month="2026-12", worker_key=CREW)
    assert pay_inquiry_url(ASK, facts) == \
        "/erp/settlement?tab=installer-pay&ip_month=2026-12&ip_open=%EA%B0%80%EC%A7%9C%EB%B0%95%EC%84%B1%ED%98%B8&ip_ask=41"
    assert pay_inquiry_url(ANSWERED, facts) == "/erp/my-installer-pay?month=2026-12&ask=41"
    # 칸이 없는 옛 알림은 그 화면 첫머리
    assert pay_inquiry_url(ASK, None) == "/erp/settlement?tab=installer-pay"
    assert pay_inquiry_url(ANSWERED, {}) == "/erp/my-installer-pay"


def test_사실_칸_검사는_달과_기사님_열쇠를_걸러낸다() -> None:
    assert "installer_pay_inquiry" in FACT_KINDS
    for bad in ({"month": "2026-13"}, {"month": "26-12"}, {"month": "2026-12-01"}, {"worker_key": ""},
                {"worker_key": "가\n나"}, {"worker_key": "가" * 81}, {"link_id": 0}):
        assert safe_facts("installer_pay_inquiry", **bad) is None, bad
    assert make_facts("installer_pay_inquiry", worker_key=" 가짜박성호 ")["worker_key"] == CREW


def test_종류_등록_4곳이_맞다() -> None:
    assert {ASK, ANSWERED} <= KNOWN_TYPES
    assert ANSWERED in DEFAULT_P1_TYPES and ASK not in DEFAULT_P1_TYPES  # 푸시는 답만
    assert push_exempt(ANSWERED) and not push_exempt(ASK)
    target = notification_target(SimpleNamespace(notification_type=ANSWERED, order_id=None, message="",
                                                 facts=make_facts("installer_pay_inquiry", link_id=41, month="2026-12")),
                                 None, SimpleNamespace(team="CONSTRUCTION", role="STAFF"), phone=True)
    assert target.url == "/erp/my-installer-pay?month=2026-12&ask=41"


# ── 문의 알림: 회계팀 · 관리자에게만, 푸시 없음 ─────────────────────────────────────

def test_문의_알림은_켜진_회계팀과_관리자에게만_가고_푸시는_없다(app, phone) -> None:
    crew = _user(CREW, "CONSTRUCTION")
    want = {_user("가짜회계", "ACCOUNTING").id, _user("가짜회계장", "ACCOUNTING", role="MANAGER").id,
            _user("가짜관리", "CS", role="ADMIN").id}
    skip = [_user("가짜시공", "CONSTRUCTION"), _user("가짜영업", "SALES"), _user("가짜상담", "CS"),
            _user("가짜출고장", "SHIPMENT", role="MANAGER"), _user("가짜쉰회계", "ACCOUNTING", active=False),
            _user("가짜손님", "ACCOUNTING", role="VIEWER")]

    assert notify_inquiry_created(db_session, _inquiry(crew, reason="UNITS"), crew.id) == len(want)
    rows = _rows(ASK)
    assert {r.target_user_id for r in rows} == want
    row = rows[0]
    assert row.target_type == "USER" and row.order_id is None and row.created_by_user_id == crew.id
    assert row.title == f"시공비 문의 · {CREW} 기사님"
    assert row.message == "12/16 붙박이장 · 주문 1039 — 자수가 다릅니다"
    assert row.facts == {"kind": "installer_pay_inquiry", "link_id": 41, "month": "2026-12", "worker_key": CREW}
    for each in rows:
        assert _state_users(each) == {each.target_user_id}
        assert not push_sender._should_push(each)  # 푸시 대상 종류가 아니다
    assert not {r.target_user_id for r in rows} & {u.id for u in skip}


def test_문의_알림_받을_사람이_없으면_0(app, phone) -> None:
    crew = _user(CREW, "CONSTRUCTION")
    assert notify_inquiry_created(db_session, _inquiry(crew), crew.id) == 0
    assert _rows(ASK) == []


def test_문의_알림이_깨져도_문의는_그대로고_0을_돌려준다(app, phone) -> None:
    _user("가짜회계", "ACCOUNTING")
    assert notify_inquiry_created(db_session, SimpleNamespace(), None) == 0  # 칸이 빠진 가짜 — 예외를 삼킨다
    assert _rows(ASK) == []


# ── 답 알림: 그 기사님에게만, 시공팀이라도 푸시는 간다 ────────────────────────────────

def test_답_알림은_그_기사님_폰으로만_가고_목록_배지에는_안_보인다(app, client, phone) -> None:
    _phone_open()
    crew, other = _user(CREW, "CONSTRUCTION"), _user("가짜이도윤", "CONSTRUCTION")
    desk = _user("가짜회계", "ACCOUNTING")
    for user in (crew, other, desk):
        _sub(user)
    inquiry = _inquiry(crew, status="DONE", answer="자수를 고쳤습니다", answered_by=desk.id)

    assert notify_inquiry_answered(db_session, inquiry, desk.id) == 1
    (row,) = _rows(ANSWERED)
    assert (row.target_type, row.target_user_id, row.title) == ("USER", crew.id, "시공비 문의에 답이 왔습니다")
    assert row.message == "12/16 붙박이장 — 회계팀 답을 확인해 주세요"
    assert "자수를 고쳤습니다" not in (row.message or "")  # 답 글 자체는 알림에 싣지 않는다
    assert row.facts == {"kind": "installer_pay_inquiry", "link_id": 41, "month": "2026-12", "worker_key": CREW}
    assert _state_users(row) == {crew.id} and phone.queued == [row.id]  # 뮤트 팀인데도 상태 · 푸시 줄이 선다
    assert push_sender._should_push(row)

    assert push_sender.send_push_for_notification(row.id, db=db_session)["sent"] == 1
    (call,) = phone.rec.calls
    sent = call["data"]
    assert call["endpoint"] == f"https://push.example/{crew.id}"  # 다른 기사님 · 회계 담당 폰에는 안 간다
    assert (sent["title"], sent["body"]) == ("시공비 문의에 답이 왔습니다", "회계팀이 답을 남겼습니다. 눌러서 확인해 주세요")
    # 시공팀은 /erp/notifications/<id>/open 을 URL 문지기가 막으므로 내 시공비 화면 그 문의 주소를 바로 싣는다.
    assert sent["data"]["deep_link"] == "/erp/my-installer-pay?month=2026-12&ask=41"
    assert "180000" not in json.dumps(sent, ensure_ascii=False) and "1039" not in json.dumps(sent, ensure_ascii=False)

    login_user(client, crew)  # 시공팀은 목록 · 배지가 여전히 0
    assert client.get("/erp/api/notifications/badge").get_json()["count"] == 0
    assert client.get("/erp/api/notifications").get_json()["notifications"] == []


def test_시공팀은_알림_열기_주소를_못_지나므로_푸시가_시공비_화면을_바로_가리킨다(app, client, phone) -> None:
    _phone_open()
    crew = _user(CREW, "CONSTRUCTION")
    notify_inquiry_answered(db_session, _inquiry(crew), None)
    (row,) = _rows(ANSWERED)
    login_user(client, crew)
    res = client.get(f"/erp/notifications/{row.id}/open")
    assert res.status_code in (301, 302, 303, 307)
    assert "/erp/shipment" in res.headers["Location"]  # 문지기가 돌려보낸다 — 그래서 푸시 주소를 직접 싣는다


def test_답_알림은_받을_계정이_없으면_0(app, phone) -> None:
    assert notify_inquiry_answered(db_session, _inquiry(SimpleNamespace(id=None), user_id=None), 1) == 0
    assert _rows(ANSWERED) == []
