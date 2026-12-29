"""시공팀 휴무 신청 — 신청 · 취소 · 받아 주기 · 안 됨(설계서 docs/specs/2026-12-17-installer-dayoff-and-notices_SPEC.md §1).

견본(이름은 지어낸 것): 기사님 '가짜기사갑'(시공팀, 출고 설정 이름과 같음) · '가짜기사을'(다른 기사님, 쉬는 날 하나) ·
출고팀 직원 하나. 출고 설정 버전은 3 에서 시작한다.
"""
from __future__ import annotations

import datetime
import itertools
import sys
import types

import pytest
from werkzeug.security import generate_password_hash

from db import db_session
from foms.services import installer_dayoff as svc
from foms.services.datetime_kst import get_today_kst
from foms.services.erp_shipment_settings import ERP_SHIPMENT_SETTINGS_KEY
from models import InstallerDayoffRequest, Notification, Order, OrderScheduleDate, SecurityLog, SystemSetting, User
from tests.support.policy_fixtures import policy_on  # noqa: F401 — fixture
from tests.support.session_login import login_user

H = {"X-Requested-With": "XMLHttpRequest"}
ME, OTHER = "가짜기사갑", "가짜기사을"
OTHER_OFF = "2099-01-05"
_seq = itertools.count(1)


def _d(n: int) -> str:
    return (get_today_kst() + datetime.timedelta(days=n)).isoformat()


def _user(name: str, team: str = "CONSTRUCTION", role: str = "STAFF") -> types.SimpleNamespace:
    """사용자를 만들고 id · 아이디 · 역할만 돌려준다(요청이 끝나면 세션이 닫혀 ORM 객체가 떨어져 나간다)."""
    user = User(username=f"dayoff_{next(_seq)}", password=generate_password_hash("pw"), role=role, team=team,
                name=name, is_active=True)
    db_session.add(user)
    db_session.commit()
    return types.SimpleNamespace(id=user.id, username=user.username, role=user.role)


def _settings(my_off: list[str] | None = None) -> None:
    value = {"construction_workers": [
        {"name": ME, "capacity": 20, "off_dates": list(my_off or [])},
        {"name": OTHER, "capacity": 15, "off_dates": [OTHER_OFF]},
    ]}
    db_session.add(SystemSetting(setting_key=ERP_SHIPMENT_SETTINGS_KEY, setting_value=value, version=3))
    db_session.commit()


def _setting() -> SystemSetting:
    db_session.expire_all()
    return db_session.query(SystemSetting).filter_by(setting_key=ERP_SHIPMENT_SETTINGS_KEY).one()


def _worker(name: str) -> dict:
    return next(w for w in _setting().setting_value["construction_workers"] if w["name"] == name)


def _order_on(day: str, workers: list[str]) -> None:
    sd = {"parties": {"customer": {"name": "가짜손님"}}, "workflow": {"stage": "CONSTRUCTION"},
          "schedule": {"construction": {"date": day, "time": "오전"}}, "shipment": {"construction_workers": workers}}
    order = Order(received_date=_d(0), customer_name="가짜손님", phone="010-0000-0000", address="가짜시 가짜로 1",
                  product="가짜장", status="CONSTRUCTION", is_erp_order=True, structured_data=sd,
                  erp_stage_code="CONSTRUCTION")
    db_session.add(order)
    db_session.flush()
    if not db_session.query(OrderScheduleDate).filter_by(order_id=order.id, kind="construction", date=day).count():
        db_session.add(OrderScheduleDate(order_id=order.id, kind="construction", date=day, source="beta_schedule"))
    db_session.commit()


@pytest.fixture
def world(app, client):
    _settings()
    me = _user(ME)
    shipper = _user("가짜출고", team="SHIPMENT")
    login_user(client, me)
    return {"client": client, "me": me, "shipper": shipper}


def _ask(client, dates, memo=None):
    return client.post("/api/construction/dayoff", json={"dates": dates, "memo": memo}, headers=H)


@pytest.fixture
def notices(monkeypatch):
    """알림 모듈을 가짜로 바꿔 몇 번 불렸는지 센다(커밋 뒤 · 처음 처리할 때만)."""
    calls: list[tuple[int, str]] = []
    fake = types.SimpleNamespace(
        notify_dayoff_decided=lambda db, req, actor_user_id=None: calls.append((req.id, req.status)) or 1)
    monkeypatch.setitem(sys.modules, "foms.services.notifications.installer_notices", fake)
    return calls


# --------------------------------------------------------------------------- #
# 7일 규칙
# --------------------------------------------------------------------------- #
def test_parse_dates_seven_day_boundary():
    today = datetime.date(2026, 12, 17)
    with pytest.raises(svc.DayoffError) as err:
        svc.parse_dates(["2026-12-23"], today)
    assert err.value.message == "휴무는 7일 전까지 신청해 주셔야 합니다."
    assert svc.parse_dates(["2026-12-24", "2026-12-24", "2026-12-25"], today) == ["2026-12-24", "2026-12-25"]


def test_api_rejects_six_days_accepts_seven(world):
    client = world["client"]
    res = _ask(client, [_d(6)])
    assert res.status_code == 400
    assert res.get_json() == {"success": False, "data": None, "error": "휴무는 7일 전까지 신청해 주셔야 합니다."}
    res = _ask(client, [_d(7)], "집안일")
    assert res.status_code == 201, res.get_json()
    data = res.get_json()["data"]
    assert data["request"]["dates"] == [_d(7)] and data["request"]["status"] == "WAITING"
    assert data["request"]["worker_name"] == ME and data["warning"] is None


# --------------------------------------------------------------------------- #
# 겹치는 날
# --------------------------------------------------------------------------- #
def test_duplicate_dates_rejected_rejected_request_frees_day(world):
    client = world["client"]
    assert _ask(client, [_d(10)]).status_code == 201
    res = _ask(client, [_d(10), _d(11)])
    assert res.status_code == 409
    assert "이미 쉬는 날이거나 신청해 둔 날입니다" in res.get_json()["error"]
    # 대조군: 안 된다고 한 신청의 날은 다시 낼 수 있다.
    req = db_session.query(InstallerDayoffRequest).one()
    svc.reject_request(db_session, request_id=req.id, actor_user_id=world["shipper"].id, reason="그날 물량 많음")
    db_session.commit()
    assert _ask(client, [_d(10)]).status_code == 201


def test_already_off_date_rejected(app, client):
    _settings(my_off=[_d(12)])
    login_user(client, _user(ME))
    res = _ask(client, [_d(12)])
    assert res.status_code == 409


def test_unknown_worker_and_non_construction(app, client):
    _settings()
    login_user(client, _user("설정에없는기사"))
    res = client.get("/api/construction/dayoff")
    assert res.status_code == 400
    assert res.get_json()["error"] == "출고 설정에 이름이 없습니다. 출고 담당에게 말씀해 주세요."
    login_user(client, _user(ME, team="SHIPMENT"))
    assert _ask(client, [_d(9)]).status_code == 403


# --------------------------------------------------------------------------- #
# 한 달 4번 이상 — 안내만
# --------------------------------------------------------------------------- #
def test_fourth_day_in_month_still_accepted_with_warning(app, client):
    first = (get_today_kst() + datetime.timedelta(days=40)).replace(day=1)
    days = [(first + datetime.timedelta(days=i)).isoformat() for i in range(4)]
    _settings(my_off=days[:3])
    login_user(client, _user(ME))
    res = _ask(client, [days[3]])
    assert res.status_code == 201
    data = res.get_json()["data"]
    assert data["month_count"] == 4
    assert data["warning"] == "이번 달 휴무가 4번이 됩니다. 물량 배정에 불리하실 수 있습니다."
    assert data["month_breakdown"] == [{"month": days[0][:7], "approved": 3, "this_request": 1, "total": 4, "warn": True}]


# --------------------------------------------------------------------------- #
# 받아 주기 · 안 됨 · 취소
# --------------------------------------------------------------------------- #
def test_approve_adds_off_dates_bumps_version_other_worker_untouched(world, notices):
    client = world["client"]
    _ask(client, [_d(20), _d(15)])
    req_id = db_session.query(InstallerDayoffRequest).one().id
    login_user(client, world["shipper"])
    listed = client.get("/api/shipment/dayoff").get_json()["data"]
    assert listed["waiting_count"] == 1 and listed["requests"][0]["id"] == req_id

    res = client.post(f"/api/shipment/dayoff/{req_id}/approve", headers=H)
    assert res.status_code == 200, res.get_json()
    assert res.get_json()["data"]["replayed"] is False
    assert _setting().version == 4
    assert _worker(ME)["off_dates"] == [_d(15), _d(20)]
    assert _worker(OTHER) == {"name": OTHER, "capacity": 15, "off_dates": [OTHER_OFF]}
    assert db_session.get(InstallerDayoffRequest, req_id).status == "APPROVED"
    assert db_session.query(SecurityLog).filter(SecurityLog.message.contains("INSTALLER_DAYOFF_APPROVE")).count() == 1
    assert notices == [(req_id, "APPROVED")]

    again = client.post(f"/api/shipment/dayoff/{req_id}/approve", headers=H)
    assert again.status_code == 200 and again.get_json()["data"]["replayed"] is True
    assert _setting().version == 4 and len(notices) == 1


def test_reject_needs_reason(world, notices):
    client = world["client"]
    _ask(client, [_d(9)])
    req_id = db_session.query(InstallerDayoffRequest).one().id
    login_user(client, world["shipper"])
    res = client.post(f"/api/shipment/dayoff/{req_id}/reject", json={"reason": "  "}, headers=H)
    assert res.status_code == 400 and res.get_json()["error"] == "안 되는 까닭을 적어 주세요."
    db_session.expire_all()
    assert db_session.get(InstallerDayoffRequest, req_id).status == "WAITING" and notices == []
    res = client.post(f"/api/shipment/dayoff/{req_id}/reject", json={"reason": "그 주 물량이 많습니다"}, headers=H)
    assert res.status_code == 200
    req = res.get_json()["data"]["request"]
    assert req["status"] == "REJECTED" and req["reject_reason"] == "그 주 물량이 많습니다"
    assert _setting().version == 3 and notices == [(req_id, "REJECTED")]


def test_cancel_only_owner_and_not_finished(world):
    client = world["client"]
    _ask(client, [_d(9)])
    req_id = db_session.query(InstallerDayoffRequest).one().id
    login_user(client, _user(OTHER))
    res = client.post(f"/api/construction/dayoff/{req_id}/cancel", headers=H)
    assert res.status_code == 403 and res.get_json()["error"] == "본인이 낸 신청만 취소할 수 있습니다."
    login_user(client, world["me"])
    res = client.post(f"/api/construction/dayoff/{req_id}/cancel", headers=H)
    assert res.status_code == 200 and res.get_json()["data"]["request"]["status"] == "CANCELED"
    # 안 된다고 한 신청은 취소하지 못한다.
    _ask(client, [_d(30)])
    other_id = db_session.query(InstallerDayoffRequest).filter_by(status="WAITING").one().id
    svc.reject_request(db_session, request_id=other_id, actor_user_id=world["shipper"].id, reason="물량 많음")
    db_session.commit()
    assert client.post(f"/api/construction/dayoff/{other_id}/cancel", headers=H).status_code == 409


def _approved(dates: list[str], user_id: int) -> int:
    req = InstallerDayoffRequest(user_id=user_id, worker_name=ME, dates=dates, status="APPROVED")
    db_session.add(req)
    db_session.commit()
    return req.id


def test_cancel_approved_removes_off_dates_from_shipment_settings(app, client):
    """받은 휴무를 취소하면 출고 설정에서도 그 날짜만 빠지고, 그날을 다시 신청할 수 있다(사장님 12-29)."""
    kept = _d(40)  # 출고 담당이 설정에서 바로 넣은 휴무
    _settings(my_off=[_d(3), _d(20), kept])
    me = _user(ME)
    req_id = _approved([_d(3), _d(20)], me.id)  # 7일 안으로 들어온 날도 취소된다
    login_user(client, _user(OTHER))
    assert client.post(f"/api/construction/dayoff/{req_id}/cancel", headers=H).status_code == 403
    assert _worker(ME)["off_dates"] == [_d(3), _d(20), kept]
    login_user(client, me)
    res = client.post(f"/api/construction/dayoff/{req_id}/cancel", headers=H)
    assert res.status_code == 200 and res.get_json()["data"]["request"]["status"] == "CANCELED"
    assert _worker(ME)["off_dates"] == [kept] and _setting().version == 4
    assert _worker(OTHER)["off_dates"] == [OTHER_OFF]
    assert db_session.query(SecurityLog).filter(SecurityLog.message.contains("source=INSTALLER_DAYOFF_CANCEL")).count() == 1
    again = client.post(f"/api/construction/dayoff/{req_id}/cancel", headers=H)
    assert again.get_json()["data"]["replayed"] is True and _setting().version == 4
    assert _ask(client, [_d(20)]).status_code == 201


def test_cancel_approved_keeps_past_days(app, client):
    """지난 휴무는 이미 쉰 날이라 남기고 오늘부터의 날만 뺀다."""
    _settings(my_off=[_d(-2), _d(0), _d(5)])
    me = _user(ME)
    req_id = _approved([_d(-2), _d(0), _d(5)], me.id)
    login_user(client, me)
    req = client.post(f"/api/construction/dayoff/{req_id}/cancel", headers=H).get_json()["data"]["request"]
    assert (req["status"], req["dates"], req["canceled_by_shipment"]) == ("CANCELED", [_d(0), _d(5)], False)
    db_session.expire_all()
    kept = db_session.get(InstallerDayoffRequest, req_id)
    assert (kept.status, kept.dates) == ("APPROVED", [_d(-2)])
    assert _worker(ME)["off_dates"] == [_d(-2)]
    res = client.post(f"/api/construction/dayoff/{req_id}/cancel", headers=H)
    assert res.status_code == 409 and res.get_json()["error"] == "이미 지난 휴무는 취소할 수 없습니다."


def test_cancel_approved_tells_shipment_team_only(app, client):
    """받은 휴무 취소만 출고팀에 알린다. 기다리던 신청을 취소할 때는 알리지 않는다."""
    _settings(my_off=[_d(9)])
    me = _user(ME)
    req_id = _approved([_d(9)], me.id)
    login_user(client, me)
    _ask(client, [_d(20)])
    waiting = db_session.query(InstallerDayoffRequest).filter_by(status="WAITING").one().id
    client.post(f"/api/construction/dayoff/{waiting}/cancel", headers=H)
    assert db_session.query(Notification).count() == 0
    for _ in range(2):  # 두 번 눌러도 한 번만 알린다
        client.post(f"/api/construction/dayoff/{req_id}/cancel", headers=H)
    row = db_session.query(Notification).one()
    assert (row.notification_type, row.target_team, row.title) == ("INSTALLER_DAYOFF_CANCELED", "SHIPMENT", "휴무 취소")
    assert row.message.startswith(f"{ME} 기사님이 휴무를 취소했습니다: ")


def test_shipment_list_puts_latest_change_first(world, app, client):
    """먼저 낸 신청이라도 방금 취소했으면 지난 신청 맨 위에 온다."""
    old, newer = _approved([_d(10)], world["me"].id), _approved([_d(11)], world["me"].id)
    login_user(client, world["me"])
    for req_id, days in ((old, 9), (newer, 5)):
        row = db_session.get(InstallerDayoffRequest, req_id)
        row.created_at = row.decided_at = datetime.datetime.now() - datetime.timedelta(days=days)
    db_session.commit()
    assert client.post(f"/api/construction/dayoff/{old}/cancel", headers=H).status_code == 200
    login_user(client, world["shipper"])
    assert [r["id"] for r in client.get("/api/shipment/dayoff?status=ALL").get_json()["data"]["requests"]][:2] == [old, newer]


def test_removing_day_in_shipment_settings_cancels_request(world, app, client):
    """출고 담당이 설정에서 뺀 날은 기사님 신청에서도 취소되고, 그날을 다시 신청할 수 있다."""
    req_id = _approved([_d(-3), _d(10), _d(11)], world["me"].id)
    other = _approved([_d(12)], world["me"].id)
    db_session.get(InstallerDayoffRequest, other).worker_name = "명단에없는이름"
    db_session.commit()
    login_user(client, world["shipper"])
    workers = [{"name": ME, "capacity": 20, "off_dates": [_d(11)]}, {"name": OTHER, "capacity": 15, "off_dates": [OTHER_OFF]}]
    client.get("/api/erp/shipment-settings")
    res = client.post("/api/erp/shipment-settings", json={"construction_workers": workers, "settings_version": 3}, headers=H)
    assert res.status_code == 200, res.get_json()
    db_session.expire_all()
    assert db_session.get(InstallerDayoffRequest, req_id).dates == [_d(-3), _d(11)]
    assert db_session.get(InstallerDayoffRequest, other).status == "APPROVED"  # 대조군: 명단에 없는 이름은 그대로
    gone = [r for r in client.get("/api/shipment/dayoff?status=ALL").get_json()["data"]["requests"] if r["status"] == "CANCELED"]
    assert [(r["dates"], r["canceled_by_shipment"]) for r in gone] == [([_d(10)], True)]
    told = db_session.query(Notification).one()
    assert (told.notification_type, told.target_user_id) == ("INSTALLER_DAYOFF_DECIDED", world["me"].id)
    assert told.message.startswith("출고에서 휴무를 취소했습니다: ")
    login_user(client, world["me"])
    assert _ask(client, [_d(10)]).status_code == 201


def test_cancel_approved_when_shipment_already_removed_it(app, client):
    """출고 담당이 먼저 뺀 날이어도 취소는 되고, 바뀐 것이 없으니 버전은 그대로다."""
    _settings(my_off=[])
    me = _user(ME)
    req_id = _approved([_d(9)], me.id)
    login_user(client, me)
    assert client.post(f"/api/construction/dayoff/{req_id}/cancel", headers=H).status_code == 200
    assert _setting().version == 3


def test_construction_user_cannot_approve_or_list(world):
    client = world["client"]
    _ask(client, [_d(9)])
    req_id = db_session.query(InstallerDayoffRequest).one().id
    assert client.get("/api/shipment/dayoff").status_code == 403
    assert client.post(f"/api/shipment/dayoff/{req_id}/approve", headers=H).status_code == 403
    assert client.post(f"/api/shipment/dayoff/{req_id}/reject", json={"reason": "x"}, headers=H).status_code == 403
    db_session.expire_all()
    assert db_session.get(InstallerDayoffRequest, req_id).status == "WAITING" and _setting().version == 3


# --------------------------------------------------------------------------- #
# 화면 자료 — 일 잡힌 날 · 그날 시공 수
# --------------------------------------------------------------------------- #
def test_views_show_work_dates_and_clashes(world):
    client = world["client"]
    day = _d(9)
    _order_on(day, [ME])
    _order_on(day, [f" {ME} ", OTHER])
    _order_on(_d(10), [OTHER])
    view = client.get("/api/construction/dayoff").get_json()["data"]
    assert view["worker_name"] == ME and view["min_date"] == _d(7) and view["today"] == _d(0)
    assert view["work_dates"] == [day]  # 오늘+9일은 늘 '다음 달 끝날' 안이다. 남의 일(_d(10))은 빠진다.
    _ask(client, [day, _d(11)])
    login_user(client, world["shipper"])
    row = client.get("/api/shipment/dayoff?status=ALL").get_json()["data"]["requests"][0]
    assert row["clashes"] == [{"date": day, "count": 2}]
    assert row["month_count"] >= 1


def test_policy_guard_on_lets_installer_ask_and_shipper_approve(world, notices, policy_on):  # noqa: F811
    """운영처럼 정책 가드를 켜도 기사님 신청 · 취소(CONSTRUCTION_EDIT)와 출고 담당 받아 주기(SHIPMENT_REFERENCE)가 지나간다."""
    client = world["client"]
    assert _ask(client, [_d(8)]).status_code == 201
    assert _ask(client, [_d(9)]).status_code == 201
    first, second = [r.id for r in db_session.query(InstallerDayoffRequest).order_by(InstallerDayoffRequest.id)]
    assert client.post(f"/api/construction/dayoff/{second}/cancel", headers=H).status_code == 200
    login_user(client, world["shipper"])
    assert client.post(f"/api/shipment/dayoff/{first}/approve", headers=H).status_code == 200
    assert _worker(ME)["off_dates"] == [_d(8)]


def test_construction_manager_cannot_approve_but_shipment_manager_can(world, notices):
    """정책은 MANAGER 를 팀과 상관없이 통과시킨다 — 휴무 받아 주기는 출고 쪽 팀장만(판정 #24)."""
    client = world["client"]
    _ask(client, [_d(9)])
    req_id = db_session.query(InstallerDayoffRequest).one().id
    login_user(client, _user("가짜시공팀장", role="MANAGER"))
    assert client.get("/api/shipment/dayoff").status_code == 403
    assert client.post(f"/api/shipment/dayoff/{req_id}/approve", headers=H).status_code == 403
    db_session.expire_all()
    assert db_session.get(InstallerDayoffRequest, req_id).status == "WAITING" and not notices
    login_user(client, _user("가짜출고팀장", team="SHIPMENT", role="MANAGER"))  # 대조군
    assert client.post(f"/api/shipment/dayoff/{req_id}/approve", headers=H).status_code == 200
    db_session.expire_all()
    assert db_session.get(InstallerDayoffRequest, req_id).status == "APPROVED"


def test_sheet_shows_owner_rules_verbatim_and_red_warning_from_fourth():
    """사장님이 첨부하라신 두 줄은 글자 그대로, 빨간 안내는 이번 달 4번째부터(판정 #24 — 서버만 재던 빈틈)."""
    from pathlib import Path

    js = Path("static/js/construction/dayoff-sheet.js").read_text(encoding="utf-8")
    assert ('<div class="fdo-rules">*최소 7일전에 휴무신청을 해주셔야 합니다.<br>'
            '*월 4회 이상 휴무시에는 물량 배정에 불리하실수 있습니다.</div>') in js
    assert '<div class="fdo-warn" data-fdo-warn hidden>' in js
    assert "el.querySelector('[data-fdo-warn]').hidden = total < 4;" in js
    admin = Path("static/js/shipment/dayoff-admin-views.js").read_text(encoding="utf-8")
    assert "*최소 7일전에 휴무신청을 해주셔야 합니다. *월 4회 이상 휴무시에는 물량 배정에 불리하실수 있습니다." in admin
