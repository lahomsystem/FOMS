"""시공 배정 · 휴무 결과 · 시공 완료 알림(설계서 2026-12-17 §2 · §3, 사장님 답 "배정 알림만 푸시로").

* 시공팀은 여전히 알림 목록 · 배지가 안 보인다. 배정 · 휴무 결과 두 종류만 받는 사람 상태와 휴대폰 푸시가 생긴다.
* 대조군: 다른 종류 알림은 시공팀에게 상태도 푸시도 안 생긴다.
* 배정 알림은 새로 넣은 이름에게만 가고, 같은 요청을 다시 보내면 다시 안 간다.
* 시공 완료 알림은 출고 · CS · 회계 팀과 그 주문 영업 담당 한 사람에게만 간다(다른 영업은 안 받는다).

이름 · 주소 · 전화는 모두 지어낸 값이다. 휴대폰 발송은 가짜 ``pywebpush`` 로 바꾼다.
"""
from __future__ import annotations

import copy
import datetime
import itertools
import json
import sys
import types
from types import SimpleNamespace

import pytest
from werkzeug.security import generate_password_hash

from db import db_session
from foms.services.datetime_kst import get_today_kst
from foms.services.erp_shipment_settings import ERP_SHIPMENT_SETTINGS_KEY
from foms.services.notifications import push_sender
from foms.services.notifications.installer_notice_text import (
    PUSH_TYPES,
    assigned_message,
    day_label,
    dayoff_message,
    done_message,
    push_parts,
)
from foms.services.notifications.installer_notices import (
    DONE_TEAMS,
    added_names,
    notify_construction_done,
    notify_dayoff_decided,
    notify_installer_assigned,
)
from foms.services.notifications.muted_teams import PUSH_ALLOWED_FOR_MUTED_TYPES, push_exempt
from foms.services.notifications.recipients import ensure_user_states, resolve_recipients_for_notification
from models import Notification, NotificationPushSubscription, NotificationUserState, Order, OrderScheduleDate
from models import SystemSetting, User
from tests.support.dashboard_cache_reset import reset_dashboard_cache as _reset_cache  # noqa: F401 — autouse fixture
from tests.support.session_login import login_user

_seq = itertools.count(1)
OLD, NEW = "가짜박성호", "가짜이도윤"
SETTINGS = {"construction_workers": [{"name": n, "capacity": 30, "off_dates": []} for n in (OLD, NEW)],
            "separate_installers": []}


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
    monkeypatch.setattr(push_sender, "enqueue_push_for_notification",
                        lambda nid, db=None: queued.append(nid) or {})
    return SimpleNamespace(rec=rec, queued=queued)


def _d(n: int = 0) -> str:
    return (get_today_kst() + datetime.timedelta(days=n)).isoformat()


def _user(name: str, team: str, role: str = "STAFF") -> User:
    user = User(username=f"inotice_{next(_seq)}", password=generate_password_hash("x"), role=role, team=team,
                name=name, is_active=True)
    db_session.add(user)
    db_session.commit()
    return user


def _sub(user: User) -> None:
    db_session.add(NotificationPushSubscription(user_id=user.id, endpoint=f"https://push.example/{user.id}",
                                                p256dh="p", auth="a"))
    db_session.commit()


def _order(workers: list[str], manager: str = "가짜영업담당") -> Order:
    if not db_session.query(SystemSetting).filter_by(setting_key=ERP_SHIPMENT_SETTINGS_KEY).count():
        db_session.add(SystemSetting(setting_key=ERP_SHIPMENT_SETTINGS_KEY, setting_value=SETTINGS, version=1))
    sd = {"parties": {"manager": {"name": manager}, "customer": {"name": "가짜한서윤", "phone": "010-0000-0000"}},
          "workflow": {"stage": "CONSTRUCTION"},
          "schedule": {"construction": {"date": _d(1), "time": "오전"}},
          "shipment": {"construction_workers": list(workers)}}
    order = Order(received_date=_d(), customer_name="가짜한서윤", phone="010-0000-0000",
                  address="가짜시 가짜구 시공로 12 101동 1001호", product="가짜장", status="CONSTRUCTION",
                  manager_name=manager, is_erp_order=True, structured_data=sd, erp_stage_code="CONSTRUCTION")
    db_session.add(order)
    db_session.flush()
    db_session.add(OrderScheduleDate(order_id=order.id, kind="construction", date=_d(1), source="beta_schedule"))
    db_session.commit()
    return order


def _rows(ntype: str, order_id=None) -> list[Notification]:
    q = db_session.query(Notification).filter_by(notification_type=ntype)
    if order_id is not None:
        q = q.filter_by(order_id=order_id)
    return q.order_by(Notification.id).all()


def _state_users(notif: Notification) -> set[int]:
    return {s.user_id for s in db_session.query(NotificationUserState).filter_by(notification_id=notif.id)}


def _send(notif_id: int) -> dict:
    return push_sender.send_push_for_notification(notif_id, db=db_session)


def _hidden_from(client, user: User) -> None:
    """시공팀 화면에는 알림 목록 · 배지가 여전히 0 이다."""
    login_user(client, user)
    assert client.get("/erp/api/notifications/badge").get_json()["count"] == 0
    body = client.get("/erp/api/notifications").get_json()
    assert body["notifications"] == [] and body["unread_count"] == 0


# ── 글 ──────────────────────────────────────────────────────────────────────

def test_알림_글은_정해진_꼴_그대로다() -> None:
    assert day_label("2026-12-23") == "12/23(수)"
    assert assigned_message("2026-12-23", "가짜한서윤", "가짜시 가짜구 시공로 12 101동 1001호") == \
        "[배정] 12/23(수) 가짜한서윤 · 가짜시 가짜구 시공로 12"
    assert assigned_message("", "가짜한서윤", "") == "[배정] 날짜 미정 가짜한서윤"
    assert dayoff_message(["2026-12-29", "2026-12-28"], True) == "휴무를 받아 주었습니다: 12/28(월), 12/29(화)"
    assert dayoff_message(["2026-12-28"], False, "그날 시공이 많습니다") == \
        "휴무가 안 됐습니다: 12/28(월) · 그날 시공이 많습니다"
    assert dayoff_message(["2026-12-28"], False) == "휴무가 안 됐습니다: 12/28(월)"
    at = datetime.datetime(2026, 12, 17, 15, 20)
    assert done_message("가짜한서윤", ["가짜박성호", "가짜이도윤"], at) == \
        "[시공 완료] 가짜한서윤 · 가짜박성호 · 가짜이도윤 기사님 · 12/17 15:20"
    assert done_message("가짜한서윤", [], at) == "[시공 완료] 가짜한서윤 · 12/17 15:20"
    assert push_parts("INSTALLER_ASSIGNED", "[배정] 12/23(수) 가짜한서윤", "2026-12-23") == \
        ("시공 배정", "12/23(수) 가짜한서윤", "/erp/construction/dashboard?date=2026-12-23")
    assert push_parts("INSTALLER_DAYOFF_DECIDED", "휴무를 받아 주었습니다: 12/28(월)") == \
        ("휴무 신청 결과", "휴무를 받아 주었습니다: 12/28(월)", "/erp/construction/dashboard")


def test_푸시_허용_종류는_두_파일이_같다() -> None:
    # 시공 첫 화면 글을 쓰는 세 종류 + 시공비 문의 답(글은 push_text 가 쓴다 — 시험은 test_installer_pay_inquiry_notices).
    assert PUSH_TYPES == {"INSTALLER_ASSIGNED", "INSTALLER_DAYOFF_DECIDED", "INSTALL_CHECKLIST_CHANGED"}
    assert PUSH_ALLOWED_FOR_MUTED_TYPES == PUSH_TYPES | {"INSTALLER_PAY_INQUIRY_ANSWERED"}
    assert push_exempt(" installer_assigned ") and not push_exempt("CONSTRUCTION_DONE") and not push_exempt(None)
    assert not push_exempt("INSTALLER_PAY_INQUIRY")  # 문의(기사님 → 회계)는 시공팀에게 갈 일이 없다
    for ntype in PUSH_ALLOWED_FOR_MUTED_TYPES:
        assert push_sender._should_push(SimpleNamespace(notification_type=ntype, is_urgent=False))


def test_added_names_는_새로_넣은_이름만() -> None:
    assert added_names([OLD], [OLD, f" {NEW} "]) == [NEW]
    assert added_names([OLD, NEW], [NEW]) == []
    assert added_names([], []) == []


# ── 배정 알림: 시공팀 폰으로만 ──────────────────────────────────────────────────

def test_배정_알림은_시공팀_폰에만_가고_목록_배지에는_안_보인다(app, client, phone) -> None:
    crew = _user(NEW, "CONSTRUCTION")
    _sub(crew)
    order = _order([OLD, NEW])

    assert notify_installer_assigned(db_session, order, [NEW], actor_user_id=None) == 1
    (row,) = _rows("INSTALLER_ASSIGNED", order.id)
    assert (row.target_type, row.target_user_id, row.title) == ("USER", crew.id, "시공 배정")
    assert row.message == f"[배정] {day_label(_d(1))} 가짜한서윤 · 가짜시 가짜구 시공로 12"
    assert _state_users(row) == {crew.id} and phone.queued == [row.id]

    assert _send(row.id)["sent"] == 1
    (call,) = phone.rec.calls
    sent = call["data"]
    assert (sent["title"], sent["body"]) == ("시공 배정", f"{day_label(_d(1))} 가짜한서윤 · 가짜시 가짜구 시공로 12")
    assert sent["data"]["deep_link"] == f"/erp/construction/dashboard?focus_order={order.id}&date={_d(1)}"
    assert sent["data"]["unread_count"] == 0  # 앱 아이콘 숫자도 0 — 목록이 안 보이니 숫자도 안 띄운다
    assert "1001호" not in json.dumps(sent, ensure_ascii=False)  # 주소는 앞부분만
    _hidden_from(client, crew)


def test_휴무_결과도_신청한_기사님_폰으로만(app, client, phone) -> None:
    crew = _user("가짜최하준", "CONSTRUCTION")
    _sub(crew)
    req = SimpleNamespace(id=7, user_id=crew.id, dates=["2026-12-28"], status="REJECTED",
                          reject_reason="그날 시공이 많습니다")
    assert notify_dayoff_decided(db_session, req) == 1
    assert notify_dayoff_decided(db_session, SimpleNamespace(id=8, user_id=crew.id, dates=[], status="PENDING")) == 0
    (row,) = _rows("INSTALLER_DAYOFF_DECIDED")
    assert (row.order_id, row.target_user_id, row.title) == (None, crew.id, "휴무 신청 결과")
    assert row.message == "휴무가 안 됐습니다: 12/28(월) · 그날 시공이 많습니다"
    assert _send(row.id)["sent"] == 1
    sent = phone.rec.calls[0]["data"]
    assert (sent["title"], sent["body"], sent["data"]["deep_link"]) == (
        "휴무 신청 결과", "휴무가 안 됐습니다: 12/28(월) · 그날 시공이 많습니다", "/erp/construction/dashboard")
    _hidden_from(client, crew)


def test_출고에서_뺀_휴무도_그_기사님_폰으로_간다(app, client, phone) -> None:
    crew = _user("가짜최하준", "CONSTRUCTION")
    _sub(crew)
    assert notify_dayoff_decided(db_session, SimpleNamespace(
        id=9, user_id=crew.id, dates=["2026-12-29", "2026-12-28"], status="CANCELED")) == 1
    (row,) = _rows("INSTALLER_DAYOFF_DECIDED")
    assert _send(row.id)["sent"] == 1
    sent = phone.rec.calls[0]["data"]
    assert (sent["title"], sent["body"]) == ("휴무 취소", "출고에서 휴무를 취소했습니다: 12/28(월), 12/29(화)")
    assert sent["data"]["deep_link"] == "/erp/construction/dashboard?dayoff=mine"
    _hidden_from(client, crew)


def test_휴무_취소_폰_알림에는_이름과_날짜가_있다() -> None:
    note = Notification(id=5, notification_type="INSTALLER_DAYOFF_CANCELED", title="휴무 취소",
                        message="가짜최하준 기사님이 휴무를 취소했습니다: 12/28(월)", is_urgent=False)
    payload = push_sender._build_payload(note)
    assert (payload["title"], payload["body"]) == ("휴무 취소", note.message)


def test_대조군_다른_종류는_시공팀에게_상태도_푸시도_없다(app, phone) -> None:
    crew = _user("가짜정우진", "CONSTRUCTION")
    _sub(crew)
    for ntype in ("SHIPMENT_ORDER_CHANGED", "CONSTRUCTION_DONE"):
        notif = Notification(notification_type=ntype, target_type="USER", target_user_id=crew.id, title="t",
                             is_urgent=True)
        db_session.add(notif)
        db_session.flush()
        assert ensure_user_states(db_session, notif, resolve_recipients_for_notification(db_session, notif)) == []
        db_session.add(NotificationUserState(notification_id=notif.id, user_id=crew.id,
                                             recipient_source="TARGET_USER"))  # 예전에 쌓인 상태가 있어도
        db_session.commit()
        assert _send(notif.id)["sent"] == 0
    assert phone.rec.calls == []


# ── 배정 알림: 출고 화면 저장에서 새로 넣은 사람만 ─────────────────────────────────

def _login_shipment(client) -> User:
    user = _user(f"가짜출고{next(_seq)}", "SHIPMENT")
    login_user(client, user)
    return user


def test_출고_저장은_새로_넣은_기사님에게만_한_번_알린다(app, client, phone) -> None:
    old_id, new_id = _user(OLD, "CONSTRUCTION").id, _user(NEW, "CONSTRUCTION").id
    oid = _order([OLD]).id
    _login_shipment(client)
    headers = {"X-Requested-With": "XMLHttpRequest", "Idempotency-Key": f"inotice-{oid}"}
    body = {"construction_workers": [OLD, NEW]}

    first = client.post(f"/api/erp/shipment/update/{oid}", json=body, headers=headers)
    assert first.status_code == 200, first.get_data(as_text=True)
    rows = _rows("INSTALLER_ASSIGNED", oid)
    assert [r.target_user_id for r in rows] == [new_id]  # 원래 있던 기사님은 안 받는다
    assert old_id not in {u for r in rows for u in _state_users(r)}
    first_id = rows[0].id

    again = client.post(f"/api/erp/shipment/update/{oid}", json=body, headers=headers)
    assert again.status_code == 200, again.get_data(as_text=True)
    assert len(_rows("INSTALLER_ASSIGNED", oid)) == 1 and phone.queued == [first_id]

    # 빼기만 하면 알림 없음
    assert client.post(f"/api/erp/shipment/update/{oid}", json={"construction_workers": [NEW]},
                       headers={"X-Requested-With": "XMLHttpRequest"}).status_code == 200
    assert len(_rows("INSTALLER_ASSIGNED", oid)) == 1


def test_주문_칸_바로_고치기도_새로_넣은_기사님에게만(app, client, phone) -> None:
    _user(OLD, "CONSTRUCTION")
    new_id = _user(NEW, "CONSTRUCTION").id
    oid = _order([OLD]).id
    login_user(client, _user("가짜관리", "CS", role="ADMIN"))
    res = client.post("/api/update_order_field",
                      json={"order_id": oid, "field_name": "construction_workers", "new_value": [OLD, NEW]})
    assert res.status_code == 200 and res.get_json()["success"] is True, res.get_data(as_text=True)
    assert [r.target_user_id for r in _rows("INSTALLER_ASSIGNED", oid)] == [new_id]


# ── 시공 완료 알림: 출고 · CS · 회계 + 그 주문 영업 담당 ───────────────────────────

def test_시공_완료는_세_팀과_그_주문_영업_담당에게만(app, phone) -> None:
    mine = _user("가짜영업담당", "SALES")
    other = _user("가짜다른영업", "SALES")
    team_users = {team: _user(f"가짜{team}", team) for team in DONE_TEAMS}
    crew = _user(OLD, "CONSTRUCTION")
    order = _order([OLD])

    assert notify_construction_done(db_session, order, [OLD]) == 4
    rows = _rows("CONSTRUCTION_DONE", order.id)
    assert sorted(r.target_team or "" for r in rows) == ["", "ACCOUNTING", "CS", "SHIPMENT"]
    (sales_row,) = [r for r in rows if not r.target_team]
    assert sales_row.target_manager_name == "가짜영업담당"
    got = set().union(*(_state_users(r) for r in rows))
    assert {u.id for u in team_users.values()} | {mine.id} <= got
    assert other.id not in got and crew.id not in got
    for r in rows:
        assert r.title == "시공 완료" and r.message.startswith(f"[시공 완료] 가짜한서윤 · {OLD} 기사님 · ")
    assert push_sender._should_push(rows[0])  # 완료 알림은 폰 푸시도(사장님 12-17 "폰 푸시도")


def test_출고_팀원이_그_주문_영업_담당이어도_한_번만(app, phone) -> None:
    """2026-12-17 스테이징 종 목록에 같은 완료 알림 두 장 — 팀 줄과 담당 줄에 같은 사람이 들어갔다."""
    both = _user("가짜출고겸영업", "SHIPMENT")
    sales = _user("가짜영업담당", "SALES")
    order = _order([OLD], manager="가짜출고겸영업, 가짜영업담당")

    notify_construction_done(db_session, order, [OLD])
    rows = _rows("CONSTRUCTION_DONE", order.id)
    per_row = [_state_users(r) for r in rows]
    assert sum(both.id in users for users in per_row) == 1  # 팀 줄 하나로만 받는다
    assert sum(sales.id in users for users in per_row) == 1  # 팀 밖 영업 담당은 담당 줄로 그대로(대조군)
    (sales_row,) = [r for r in rows if not r.target_team]
    assert sales_row.target_manager_name == "가짜영업담당"


def test_시공_완료_같은_요청을_다시_보내도_알림은_한_번(app, client, phone, monkeypatch) -> None:
    """설계서 2026-12-17 시험 줄 — 기사님 폰이 [시공 완료]를 두 번 보내도(같은 요청 열쇠) 완료 알림은 한 벌만."""
    monkeypatch.setenv("FOMS_CONSTRUCTION_GATE_ENABLED", "0")
    _user("가짜영업담당", "SALES")
    for team in DONE_TEAMS:
        _user(f"가짜{team}", team)
    crew = _user(OLD, "CONSTRUCTION")
    oid = _order([OLD]).id
    login_user(client, crew)
    headers = {"X-Requested-With": "XMLHttpRequest", "Idempotency-Key": f"inotice-done-{oid}"}

    first = client.post(f"/api/orders/{oid}/construction/complete", json={}, headers=headers)
    assert first.status_code == 200, first.get_data(as_text=True)
    assert len(_rows("CONSTRUCTION_DONE", oid)) == 4
    again = client.post(f"/api/orders/{oid}/construction/complete", json={}, headers=headers)
    assert again.status_code in (200, 409), again.get_data(as_text=True)  # 다시 받아 주든 막든
    assert len(_rows("CONSTRUCTION_DONE", oid)) == 4  # 알림은 처음 한 벌 그대로


def test_영업_담당이_모두_세_팀_사람이면_담당_줄은_없다(app, phone) -> None:
    _user("가짜CS겸영업", "CS")
    order = _order([OLD], manager="가짜CS겸영업")
    assert notify_construction_done(db_session, order, [OLD]) == 3
    assert all(r.target_team in DONE_TEAMS for r in _rows("CONSTRUCTION_DONE", order.id))


def test_영업_몫이_없는_주문은_세_팀만(app, phone) -> None:
    order = _order([OLD], manager="가짜없는사람")
    assert notify_construction_done(db_session, order, [OLD]) == 3
    assert all(r.target_team in DONE_TEAMS for r in _rows("CONSTRUCTION_DONE", order.id))


def test_시공_완료는_사무실_폰_푸시_대상이다() -> None:
    """사장님 12-17 "폰 푸시도" — 완료 알림은 P1 이라 출고 · CS · 회계 · 영업 폰에도 간다(시공팀은 위 대조군대로 0)."""
    from foms.services.notifications.push_sender import _should_push

    assert _should_push(Notification(notification_type="CONSTRUCTION_DONE", is_urgent=False))
    assert not _should_push(Notification(notification_type="AS_DRAWING", is_urgent=False))  # 벨만 가는 종류(대조군)


# ── 배정 알림: 주문 화면 시공자 칸 · AS 추천 [넣기] 길(판정 #25 — 두 길에서 푸시가 빠져 있었다) ──────────

def test_주문_화면_전체_저장도_새로_넣은_기사님에게만(app, client, phone) -> None:
    _user(OLD, "CONSTRUCTION")
    new_id = _user(NEW, "CONSTRUCTION").id
    order = _order([OLD])
    oid, sd = order.id, copy.deepcopy(order.structured_data)
    login_user(client, _user("가짜관리2", "CS", role="ADMIN"))
    sd["site"] = {"address_full": "가짜시 가짜구 시공로 12 101동 1001호"}  # 폼 저장 필수값(주소 · 제품명)
    sd["items"] = [{"product_name": "가짜장"}]
    sd["shipment"]["construction_workers"] = [OLD, NEW]
    res = client.put(f"/api/orders/{oid}/structured", json={"structured_data": sd})
    assert res.status_code == 200, res.get_data(as_text=True)
    assert [r.target_user_id for r in _rows("INSTALLER_ASSIGNED", oid)] == [new_id]
    # 시공자 칸을 그대로 두고 다시 저장하면 알림 없음
    assert client.put(f"/api/orders/{oid}/structured", json={"structured_data": sd}).status_code == 200
    assert len(_rows("INSTALLER_ASSIGNED", oid)) == 1


def test_AS_추천_넣기도_AS_에_새로_들어간_기사님에게만(app, phone) -> None:
    from tests.support import ship_recommend_paths as commit_mod

    _user(OLD, "CONSTRUCTION")
    new_id = _user(NEW, "CONSTRUCTION").id
    as_id = _order([OLD]).id
    commit_mod._notify_as_installers(db_session, as_id, {"previous_names": [OLD], "assigned_names": [OLD, NEW]}, None)
    assert [r.target_user_id for r in _rows("INSTALLER_ASSIGNED", as_id)] == [new_id]
    # 출고 이름이 비어 AS 이름이 그대로면(assigned_names 빔) 새로 넣은 사람이 없다
    commit_mod._notify_as_installers(db_session, as_id, {"previous_names": [OLD], "assigned_names": []}, None)
    assert len(_rows("INSTALLER_ASSIGNED", as_id)) == 1



def test_완료_알림은_기사님_시공_완료_두_길에서만_부른다() -> None:
    """사무실 완료(CS 완료 · 지방 완료 · AS 닫기)에서는 안 보낸다(질문 창 답 '기사님이 누를 때만' — 부르는 곳 목록으로 잰다)."""
    import pathlib
    import re

    callers = sorted(
        p.as_posix() for p in pathlib.Path("foms").rglob("*.py")
        if re.search(r"\bnotify_construction_done\(", p.read_text(encoding="utf-8"))
        and p.as_posix() not in ("foms/services/notifications/installer_notices.py",
                                 "foms/areas/notify/service/installer_notices.py")
    )
    assert callers == [
        "foms/api/construction/item_done.py", "foms/api/construction/orders.py",
        # 위 두 길을 옮긴 새 자리
        "foms/areas/construction_work/service/complete.py",
        "foms/areas/construction_work/service/visit_finish.py",
    ]


def test_AS_재방문_배정_푸시는_지난_처음_시공일이_아니라_이번_방문날() -> None:
    """판정 #12 — AS 방문일 · 열린 재방문 날을 먼저 본다(누르면 그날 시공 첫 화면이 열린다)."""
    from foms.services.notifications.installer_notice_text import assigned_day

    today = datetime.date(2026, 12, 17)
    first = {"schedule": {"construction": {"date": "2026-11-10"}}}
    assert assigned_day(first, today) == "2026-11-10"  # 대조군: 방문날이 없으면 시공일
    as_sd = copy.deepcopy(first)
    as_sd["schedule"]["as_visit"] = {"date": "2026-12-21"}
    assert assigned_day(as_sd, today) == "2026-12-21"
    rm = copy.deepcopy(first)
    rm["remake"] = {"current_cycle_id": "c1",
                    "cycles": [{"cycle_id": "c1", "status": "MAKING", "visit": {"date": "2026-12-22"}}]}
    assert assigned_day(rm, today) == "2026-12-22"
    rm["remake"]["cycles"][0]["status"] = "CLOSED"  # 닫힌 재방문은 안 본다
    assert assigned_day(rm, today) == "2026-11-10"
    assert assigned_message(assigned_day(as_sd, today), "가짜한서윤", "").startswith("[배정] 12/21(월)")
