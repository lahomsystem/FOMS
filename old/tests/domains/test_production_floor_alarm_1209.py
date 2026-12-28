"""생산 현장 알람 2026-12-09 사장님 결정 — 중요한 일 여섯은 반장 · 그 도면을 작업한 사람 모두 전체 화면으로 받는다.

중요한 일: 도면 바뀜 · 도면 수정 중 · 주문 · 품목 취소 · 보류 · 공장 옮김 · 시공일 당겨짐. 받는 사람은 그 주문 공장 반장과 그 도면을
작업 중이거나 완료한 사람이다. 한 사람이 한 사건에 두 번 받지 않는다(작업도 한 반장은 하나만). 시공일 조건(생산 단계 · 이틀 안 ·
당겨짐만 · 시작 전 외주 시공 빼기)은 그대로다.

2026-12-10 부터는 그 공장 생산팀의 안 만진 사람도 받는다(넓힌 규칙의 시험은 ``test_production_floor_alarm_1210.py``). 여기서 받지 않는 사람은
다른 공장 생산팀 · 다른 팀 · 누른 사람이다.

되돌리면 실패: 다른 공장 · 다른 팀 사람에게 알람 · 반장이 못 받음 · 작업도 한 반장이 두 번 받음 · 한 번에 적은 공장 옮김 둘로 두 번 받음 ·
미뤄진 시공일이나 이틀 밖 시공일에 알람.
"""
from __future__ import annotations

import pytest

from db import db_session
from foms.services.notifications import production_change
from foms.services.production import floor_alarm
from foms.services.production import floor_alarm_text as T
from models import Order
from tests.domains.test_production_floor_alarm_stops import _replace
from tests.support.production_factory_seed import factory_user
from tests.support.production_floor_alarm_seed import alarm_order, alarms, capture, fire, kinds, switch_on
from tests.support.production_part_claim_seed import finish, login, make_user, mark


@pytest.fixture
def shop(client, monkeypatch):
    """도면 3장 주문 — 반장(재단 파트도 함)이 1번 재단 작업 중 · 2번 재단 완료, 김재단이 3번 재단 작업 중, 이재단은 안 만졌다.
    한이공장은 2공장 생산팀(이 주문 도면은 1공장뿐이라 받지 않는다) · 김도면은 도면팀."""
    switch_on(monkeypatch)
    capture(monkeypatch)
    people = {"lead": make_user("박반장", part="cut", lead=True), "kim": make_user("김재단", part="cut"),
              "lee": make_user("이재단", part="cut"), "admin": make_user("관리", team="CS", role="ADMIN"),
              "draw": make_user("김도면", team="DRAWING"), "far": factory_user("한이공장", factory=2, part="cut")}
    order = alarm_order(3)
    login(client, people["lead"])
    assert mark(client, order, 0, "cut", "take", "none").status_code == 200
    assert finish(client, order, 1, "cut").status_code == 200
    login(client, people["kim"])
    assert mark(client, order, 2, "cut", "take", "none").status_code == 200
    assert alarms() == []
    return {"order": order, **people}


def _change(order_id: int, kind: str, detail: str, actor) -> None:
    production_change.apply_production_change_alert(db_session, db_session.get(Order, order_id), kind, detail,
                                                    actor_user_id=actor.id, actor_name=actor.name)
    db_session.commit()
    production_change.finalize_production_change_alert(db_session, [], created_new=False)


def test_hold_reaches_the_lead_and_workers_and_the_untouched_same_factory_worker_only(shop):
    fire("hold", shop["order"], shop["admin"], reason="자재")
    assert kinds(shop["kim"].id) == ["STOP_HOLD"]  # 작업 중인 사람(양성)
    assert kinds(shop["lead"].id) == ["STOP_HOLD"]  # 반장(양성) — 작업도 했지만 하나만
    assert kinds(shop["lee"].id) == ["STOP_HOLD"]  # 안 만진 같은 공장 생산팀도 받는다(2026-12-10 — 반장 글)
    assert alarms(shop["far"].id) == [] and alarms(shop["draw"].id) == []  # 다른 공장 생산팀 · 다른 팀(음성)
    assert all(n.is_urgent for n in alarms())
    # 반장이 작업 중이기도 하니 '멈추세요' 글을 받는다(반장 글보다 작업자 글이 먼저).
    assert alarms(shop["lead"].id)[0].title == "멈추세요 — 보류됐어요"


def test_lead_who_worked_and_finished_hears_a_replaced_drawing_once(shop):
    order = shop["order"]
    fire("drawing_replaced", order, shop["draw"], **_replace(order, 0, 1, 2))
    assert kinds(shop["lead"].id) == ["STOP_DRAWING"]  # 작업 중 · 완료 · 반장 셋에 걸리지만 한 번만
    assert kinds(shop["kim"].id) == ["STOP_DRAWING"] and kinds(shop["lee"].id) == ["STOP_DRAWING"]  # 안 만진 같은 공장도 하나
    assert alarms(shop["far"].id) == [] and alarms(shop["draw"].id) == []  # 다른 공장 생산팀 · 누른 도면팀(음성)


def test_two_factory_moves_in_one_write_reach_the_lead_once(shop):
    """한 번의 쓰기에서 옮겨 갈 공장별로 적은 두 줄 — 반장은 그 주문 공장 반장이라 둘 다 걸리지만 하나만 받는다."""
    order, lead2 = shop["order"], factory_user("이반장", factory=2, lead=True)
    floor_alarm.note(db_session, "factory_moved", order.id, shop["draw"], drawing_keys=[order.keys[2]], to_factory=2,
                     from_factories=[1])
    floor_alarm.note(db_session, "factory_moved", order.id, shop["draw"], drawing_keys=[order.keys[0]], to_factory=1,
                     from_factories=[2])
    db_session.commit()
    floor_alarm.flush(db_session)
    assert kinds(shop["lead"].id) == ["STOP_FACTORY"] and kinds(lead2.id) == ["STOP_FACTORY"]
    # 옮기기 전 · 뒤 두 공장이 다 걸려도 같은 공장 생산팀은 하나만(이재단 = 1공장, 한이공장 = 2공장). 누른 도면팀은 못 받는다.
    assert kinds(shop["lee"].id) == ["STOP_FACTORY"] and kinds(shop["far"].id) == ["STOP_FACTORY"]
    assert alarms(shop["draw"].id) == []


def test_pulled_forward_date_reaches_the_lead_and_the_same_factory_team_only(shop):
    order = shop["order"]
    _change(order.id, "construction_date", "12/2 → 11/30", shop["admin"])
    assert [n.notification_type for n in alarms()] == [T.STOP_DATE] * 3  # 반장(작업도 함) 하나 · 김재단 하나 · 이재단 하나
    assert {n.target_user_id for n in alarms()} == {shop["lead"].id, shop["kim"].id, shop["lee"].id}
    assert alarms(shop["far"].id) == [] and alarms(shop["draw"].id) == []  # 다른 공장 생산팀 · 다른 팀(음성)


def test_later_date_reaches_nobody(shop):
    _change(shop["order"].id, "construction_date", "11/29 → 11/30", shop["admin"])
    assert alarms() == []


def test_pulled_forward_date_outside_two_days_reaches_nobody(shop, client):
    far = alarm_order(1, build="2026-12-05")
    login(client, shop["kim"])
    assert mark(client, far, 0, "cut", "take", "none").status_code == 200
    _change(far.id, "construction_date", "12/9 → 12/5", shop["admin"])
    assert alarms() == []
