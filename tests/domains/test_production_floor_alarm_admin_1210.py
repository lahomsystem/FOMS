"""생산 현장 알람 2026-12-10 사장님 결정 둘째 — 관리자도 멈춤 알람을 받는다(폰 알림 없이 화면만).

설계서 ``docs/specs/2026-12-10-floor-alarm-admin-and-wake_SPEC.md``. 사장님 "관리자도 받게 해 봐" → 사이렌(멈춤) 여섯만, 띠는 안 받는다.
"화면 켤 때만" → 폰 알림은 없다. 멈춤은 공용 긴급 창이라 관리자가 ERP 어느 화면에 있든 빨간 창이 뜨고, 화면을 다시 켜면 다시 뜬다.

* 받는 관리자: 생산 보기 모드가 관리자인 켜진 직원 계정 — 공장 상관없이(2공장 주문도).
* 받지 않는 경우: 누른 관리자 본인 · 꺼진 관리자 계정 · 생산 단계가 아닌 주문 · 띠(보류 풀림 · 불량 알림).

되돌리면 실패: 관리자가 못 받음 · 2공장 주문은 못 받음 · 관리자에게 폰 알림 · 누른 관리자 본인이 받음 · 꺼진 계정이 받음 ·
생산 단계 밖에서 받음 · 보류 풀림 · 불량 띠를 관리자가 받음 · 풀림 때 관리자의 멈춤 창이 안 닫힘.
"""
from __future__ import annotations

import pytest

from db import db_session
from foms.services.production import floor_alarm_text as T
from models import User
from tests.support.order_sd_patch import patch_sd
from tests.support.production_factory_seed import factory_user, mixed_order
from tests.support.production_floor_alarm_seed import alarm_order, alarms, capture, fire, kinds, state_of, switch_on
from tests.support.production_part_claim_seed import login, make_user, mark


@pytest.fixture
def plant(client, monkeypatch):
    """1공장 반장 · 재단, 2공장 반장, 관리자 둘(하나는 꺼짐), 영업."""
    switch_on(monkeypatch)
    wire = capture(monkeypatch)
    people = {
        "lead": make_user("박반장", lead=True), "cut": make_user("이재단", part="cut"),
        "lead2": factory_user("이공장반장", factory=2, lead=True),
        "admin": make_user("사장", team="CS", role="ADMIN"), "admin_off": make_user("옛관리", team="CS", role="ADMIN"),
        "sales": make_user("영업서", team="SALES", role="MANAGER"),
    }
    db_session.get(User, people["admin_off"].id).is_active = False
    db_session.commit()
    return {"wire": wire, "client": client, **people}


def test_admin_gets_the_stop_with_the_lead_words_on_screen_but_no_phone_push(plant):
    order, wire = alarm_order(2), plant["wire"]
    fire("hold", order, plant["sales"], reason="자재")
    got = alarms(plant["admin"].id)
    assert [n.notification_type for n in got] == [T.STOP_HOLD] and got[0].is_urgent
    assert got[0].title == alarms(plant["lead"].id)[0].title == "주문이 보류됐어요"  # 반장 글 그대로
    assert got[0].id not in wire.pushed  # 폰 알림 없음(사장님 "화면 켤 때만")
    assert alarms(plant["lead"].id)[0].id in wire.pushed  # 대조군: 반장은 폰 알림도 받는다
    assert [b["urgent"] for b in wire.to(plant["admin"].id)] == [True]  # 화면(실시간)은 긴급으로 간다
    assert alarms(plant["admin_off"].id) == []  # 꺼진 관리자 계정(음성)


def test_admin_hears_every_factory(plant):
    order2 = mixed_order(2, f2=(0, 1))  # 2공장 도면만 있는 주문
    fire("hold", order2, plant["sales"], reason="자재")
    assert kinds(plant["admin"].id) == ["STOP_HOLD"]
    assert kinds(plant["lead2"].id) == ["STOP_HOLD"] and kinds(plant["lead"].id) == []  # 대조군: 반장은 자기 공장만


def test_the_admin_who_pressed_is_not_told(plant):
    order = alarm_order(2)
    fire("hold", order, plant["admin"], reason="자재")
    assert alarms(plant["admin"].id) == []
    assert kinds(plant["lead"].id) == ["STOP_HOLD"]  # 대조군: 다른 사람은 받는다


def test_outside_production_stage_admin_is_not_told(plant):
    order, client = alarm_order(2), plant["client"]
    login(client, plant["cut"])
    assert mark(client, order, 0, "cut", "take", "none").status_code == 200
    patch_sd(order.id, lambda sd: sd["workflow"].update(stage="CONSTRUCTION"))
    fire("hold", order, plant["sales"], reason="자재")
    assert {n.target_user_id for n in alarms()} == {plant["cut"].id}  # 작업 중인 사람만


def test_admin_gets_no_band_and_the_stop_closes_on_release(plant):
    order, wire = alarm_order(2), plant["wire"]
    fire("hold", order, plant["sales"], reason="자재")
    stop = alarms(plant["admin"].id)[0]
    wire.sent.clear()
    fire("hold_released", order, plant["sales"])
    assert kinds(plant["admin"].id) == ["STOP_HOLD"]  # 보류 풀림 띠는 없다
    assert state_of(stop.id).archived_at is not None  # 안 누른 멈춤 창은 닫힌다
    assert {"urgent": False, "floor_closed": True, "notification_ids": [stop.id]} in wire.to(plant["admin"].id)
    fire("defect", order, plant["cut"], label="파손")
    assert kinds(plant["admin"].id) == ["STOP_HOLD"] and "NOTICE_DEFECT" in kinds(plant["lead"].id)  # 불량 띠도 반장만
