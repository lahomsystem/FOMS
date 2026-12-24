"""생산 현장 알람 — 관리자는 받지 않는다(사장님 2026-12-14 "관리자가 생산 관련 사이렌 알람 & 생산 관련 알람은 안 받게").

2026-12-10 에 관리자도 멈춤(사이렌)을 받게 했던 것(설계서 ``docs/specs/2026-12-10-floor-alarm-admin-and-wake_SPEC.md``)을 되돌린다.
관리자 = 생산 보기 모드가 관리자인 계정(``role == "ADMIN"``). 멈춤 · 띠 · 담당 받음 모두 안 간다. 이미 받아 두고 안 누른 생산 알람도
다시 띄우지 않는다(생산 알람 다시 받기 API · 공용 긴급 창 다시 받기 API 둘 다).

되돌리면 실패: 관리자가 멈춤을 받음(1공장 · 2공장) · 담당을 받은 관리자에게 알람 · 받아 둔 생산 사이렌이 관리자 화면에 다시 뜸.
대조군: 같은 사건에서 반장 · 작업자는 그대로 받고, 생산 알람이 아닌 긴급 알림은 관리자에게 그대로 다시 뜬다.
"""
from __future__ import annotations

import pytest

from db import db_session
from foms.services.production import floor_alarm_rules
from foms.services.production import floor_alarm_text as T
from models import Notification, NotificationRecipientSource, NotificationUserState
from tests.support.production_factory_seed import factory_user, mixed_order
from tests.support.production_floor_alarm_seed import SWITCH, alarm_order, alarms, capture, fire, kinds
from tests.support.production_part_claim_seed import login, make_user

PENDING = "/api/production/alarms/pending"
PENDING_URGENT = "/erp/api/notifications/pending-urgent"


@pytest.fixture
def plant(client, monkeypatch):
    """1공장 반장 · 재단, 2공장 반장, 관리자, 영업. 시계는 그대로 둔다(다시 받기 API 가 지금 시각으로 기간을 본다)."""
    monkeypatch.setenv(SWITCH, "on")
    capture(monkeypatch)
    return {
        "client": client,
        "lead": make_user("박반장", lead=True), "cut": make_user("이재단", part="cut"),
        "lead2": factory_user("이공장반장", factory=2, lead=True),
        "admin": make_user("사장", team="CS", role="ADMIN"),
        "sales": make_user("영업서", team="SALES", role="MANAGER"),
    }


def test_admin_gets_no_stop_in_any_factory(plant):
    fire("hold", alarm_order(2), plant["sales"], reason="자재")
    fire("hold", mixed_order(2, f2=(0, 1)), plant["sales"], reason="자재")  # 2공장 도면만 있는 주문
    assert alarms(plant["admin"].id) == []
    assert kinds(plant["lead"].id) == ["STOP_HOLD"] and kinds(plant["lead2"].id) == ["STOP_HOLD"]  # 대조군: 반장은 받는다


def test_admin_given_a_part_gets_no_alarm(plant):
    order = alarm_order(2)
    fire("given", order, plant["lead"], drawing_key=order.keys[0], part="cut", to=[plant["admin"].id, plant["cut"].id])
    assert alarms(plant["admin"].id) == []
    assert kinds(plant["cut"].id) == ["NEW_GIVEN"]  # 대조군: 파트 계정은 받는다


def test_alarms_the_admin_already_had_are_not_shown_again(plant, monkeypatch):
    client, admin, order = plant["client"], plant["admin"], alarm_order(2)
    # 12-14 전에 받아 둔 사이렌 — 옛 받는 사람 문(관리자도 통과)으로 진짜 길을 지나 만든다.
    with monkeypatch.context() as m:
        m.setattr(floor_alarm_rules, "can_receive", lambda user: user is not None)
        fire("given", order, plant["lead"], drawing_key=order.keys[0], part="cut", to=[admin.id, plant["cut"].id])
    old = alarms(admin.id)
    assert [n.notification_type for n in old] == [T.NEW_GIVEN] and old[0].is_urgent
    # 생산 알람이 아닌 긴급 알림(대조군) — 관리자에게 그대로 다시 떠야 한다.
    other = Notification(notification_type="URGENT_MENTION", target_type="USER", target_user_id=admin.id, is_urgent=True,
                         title="급한 일", message="확인해 주세요", is_read=False)
    db_session.add(other)
    db_session.flush()
    db_session.add(NotificationUserState(notification_id=other.id, user_id=admin.id,
                                         recipient_source=NotificationRecipientSource.TARGET_USER))
    other_id = int(other.id)
    db_session.commit()
    login(client, admin)
    assert client.get(PENDING).get_json()["data"] == {"urgent": [], "notices": []}
    items = client.get(PENDING_URGENT).get_json()["data"]["items"]
    assert [i["notification_id"] for i in items] == [other_id]
    login(client, plant["cut"])  # 대조군: 작업자 화면에는 그대로 뜬다
    assert [a["notification_type"] for a in client.get(PENDING).get_json()["data"]["urgent"]] == [T.NEW_GIVEN]
    assert [i["notification_type"] for i in client.get(PENDING_URGENT).get_json()["data"]["items"]] == [T.NEW_GIVEN]
