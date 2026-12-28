"""생산 현장 알람 2026-12-10 사장님 결정 — 멈춤 알람은 그 공장 생산팀 나머지 계정 모두에게도 간다(폰 알림 없이 화면만).

설계서 ``docs/specs/2026-12-10-floor-alarm-whole-factory_SPEC.md``. 2026-12-10 운영 5904번: 작업 기록이 0줄인 생산 단계 주문의 품목을 취소했더니
받는 사람이 1공장 반장 셋뿐이었고, 그 시각 공장 태블릿에 들어가 있던 반장 아닌 생산팀 계정에는 소리가 나지 않았다. 알람은 기기가 아니라
계정으로 가므로 받는 사람을 "그 공장 생산팀 모두"로 넓힌다.

* 넓히는 알람: 멈춤(STOP_DRAWING · REVISING · HOLD · CANCELLED · FACTORY · DATE) — 생산 단계 주문일 때만. 글은 반장 글과 같다.
* 넓혀서 받는 사람은 폰 알림이 없다(공장 사람 모두의 폰이 매번 울리지 않게). 작업 중인 사람 · 완료한 사람 · 반장은 지금처럼 폰 알림도 받는다.
* 그대로: 띠(NOTICE_*) · 담당 변경(NEW_GIVEN · STOP_TAKEN). 한 사람은 한 사건에 하나만.
* 받지 않는 사람: 다른 공장 생산팀 · 다른 팀 · 누른 사람 · 꺼진 계정 · 파트도 반장도 아닌 계정(받는 사람 문).

되돌리면 실패: 반장 아닌 같은 공장 생산팀이 못 받음 · 다른 공장 · 다른 팀 · 꺼진 계정 · 누른 사람이 받음 · 넓혀 받은 사람에게 폰 알림이 걸림 ·
반장 · 작업자의 폰 알림이 빠짐 · 한 사람이 같은 사건에 둘 이상 받음 · 생산 단계가 아닌 주문에도 넓힘 · 풀림 띠 · 담당 변경이 넓혀짐.
"""
from __future__ import annotations

import pytest

from db import db_session
from foms.services.notifications import production_change
from foms.services.production import floor_alarm
from foms.services.production import floor_alarm_text as T
from models import Order, User
from tests.support.order_sd_patch import patch_sd
from tests.support.production_factory_seed import factory_user
from tests.support.production_floor_alarm_seed import alarm_order, alarms, capture, fire, give, kinds, state_of, switch_on
from tests.support.production_part_claim_seed import finish, login, make_user, mark

#: 반장 글(넓혀서 받는 사람이 받는 글) — 품목 취소.
LEAD_WORDS = ("품목이 취소됐어요", "어느 품목인지 주문 화면에서 확인해 주세요.")


@pytest.fixture
def plant(client, monkeypatch):
    """1공장: 반장 둘 · 재단 이재단 · 엣지 박엣지 · 조립 최조립. 2공장: 반장 · 재단. 그 밖: 도면팀 · 영업 · 꺼진 계정 · 파트 없는 생산팀."""
    switch_on(monkeypatch)
    wire = capture(monkeypatch)
    people = {
        "lead": make_user("박반장", lead=True), "lead_b": make_user("김반장", lead=True),
        "cut": make_user("이재단", part="cut"), "edge": make_user("박엣지", part="edge"), "asm": make_user("최조립", part="assemble"),
        "lead2": factory_user("이공장반장", factory=2, lead=True), "cut2": factory_user("이공장재단", factory=2, part="cut"),
        "draw": make_user("김도면", team="DRAWING"), "sales": make_user("영업서", team="SALES", role="MANAGER"),
        "off": make_user("꺼진재단", part="cut"), "plain": make_user("그냥생산", team="PRODUCTION"),
    }
    db_session.get(User, people["off"].id).is_active = False
    db_session.commit()
    return {"wire": wire, "client": client, **people}


def _change(order_id: int, kind: str, detail: str, actor) -> None:
    """쓰기 자리들이 하는 차례 그대로 — 커밋 전 apply, 커밋, 커밋 뒤 finalize."""
    production_change.apply_production_change_alert(db_session, db_session.get(Order, order_id), kind, detail,
                                                    actor_user_id=actor.id, actor_name=actor.name)
    db_session.commit()
    production_change.finalize_production_change_alert(db_session, [], created_new=False)


def _receivers() -> set[int]:
    return {n.target_user_id for n in alarms()}


# --------------------------------------------------------------------------- #
# ① 운영 5904번 — 작업 기록 0줄인 생산 단계 주문의 품목 취소
# --------------------------------------------------------------------------- #
def test_item_cancel_of_an_untouched_order_reaches_the_leads_and_the_whole_factory_team(plant):
    order = alarm_order(2)  # 아무도 카드를 안 눌렀다(작업 기록 0줄)
    _change(order.id, "item_cancel", "붙박이장 취소", plant["sales"])
    assert _receivers() == {plant[k].id for k in ("lead", "lead_b", "cut", "edge", "asm")}  # 1공장 반장 + 생산팀 나머지 모두
    for key in ("lead", "lead_b", "cut", "edge", "asm"):
        got = alarms(plant[key].id)
        assert [n.notification_type for n in got] == [T.STOP_CANCELLED]
        assert (got[0].title, got[0].message.split("\n")[-1]) == LEAD_WORDS  # 반장 글 그대로
        assert got[0].is_urgent
    for key in ("lead2", "cut2"):  # 다른 공장 생산팀(음성)
        assert alarms(plant[key].id) == []
    for key in ("draw", "sales"):  # 다른 팀 · 누른 사람(음성)
        assert alarms(plant[key].id) == []
    assert alarms(plant["off"].id) == [] and alarms(plant["plain"].id) == []  # 꺼진 계정 · 파트도 반장도 아닌 계정(받는 사람 문)


def test_the_one_who_pressed_is_never_told_even_if_he_is_on_the_factory_team(plant):
    order = alarm_order(2)
    _change(order.id, "item_cancel", "붙박이장 취소", plant["cut"])  # 같은 공장 생산팀 사람이 직접 취소함
    assert plant["cut"].id not in _receivers()
    assert _receivers() == {plant[k].id for k in ("lead", "lead_b", "edge", "asm")}


# --------------------------------------------------------------------------- #
# ② 폰 알림 — 넓혀서 받은 사람은 없다. 작업 · 완료 · 반장은 있다
# --------------------------------------------------------------------------- #
def test_phone_push_skips_the_widened_people_but_not_workers_finishers_and_leads(plant):
    order, client, wire = alarm_order(3), plant["client"], plant["wire"]
    login(client, plant["cut"])
    assert mark(client, order, 0, "cut", "take", "none").status_code == 200  # 이재단 = 작업 중
    login(client, plant["asm"])
    assert finish(client, order, 1, "assemble").status_code == 200  # 최조립 = (조립) 완료한 사람 — 엣지는 12-10부터 보기만
    assert alarms() == []
    fire("hold", order, plant["sales"], reason="자재")
    got = {key: alarms(plant[key].id) for key in ("lead", "lead_b", "cut", "edge", "asm")}
    assert all(len(rows) == 1 and rows[0].notification_type == T.STOP_HOLD for rows in got.values())
    assert got["cut"][0].title == "멈추세요 — 보류됐어요"  # 작업 중 = 작업자 글
    assert got["asm"][0].title == got["lead"][0].title == "주문이 보류됐어요"  # 완료한 사람 · 반장 · 넓혀 받은 사람 = 같은 글
    assert got["edge"][0].title == got["lead_b"][0].title == "주문이 보류됐어요"
    # 폰 알림: 작업 중 · 완료 · 반장 둘 = 넷 — 넓혀서 받은 박엣지는 없다.
    assert sorted(wire.pushed) == sorted(got[k][0].id for k in ("cut", "asm", "lead", "lead_b"))
    assert got["edge"][0].id not in wire.pushed
    # 화면(실시간)은 넓혀서 받은 사람에게도 긴급으로 간다 — 태블릿에서 울린다.
    assert [b["urgent"] for b in wire.to(plant["edge"].id)] == [True]
    assert wire.to(plant["edge"].id)[0]["notification_id"] == got["edge"][0].id


# --------------------------------------------------------------------------- #
# ③ 한 사람은 한 사건에 하나
# --------------------------------------------------------------------------- #
def test_one_person_gets_one_alarm_per_event_even_when_he_fits_several_turns(plant):
    """반장이면서 작업 중이고 완료도 한 사람 · 작업 중이면서 생산팀인 사람 · 같은 보류를 두 번 적어도 한 번씩."""
    order, client = alarm_order(3), plant["client"]
    login(client, plant["lead"])
    assert mark(client, order, 0, "cut", "take", "none").status_code == 200  # 반장 = 작업 중 + 반장 + 생산팀
    assert finish(client, order, 1, "cut").status_code == 200  # 반장 = 완료도 함
    login(client, plant["cut"])
    assert mark(client, order, 2, "cut", "take", "none").status_code == 200  # 이재단 = 작업 중 + 생산팀
    floor_alarm.note(db_session, "hold", order.id, plant["sales"], reason="자재")
    floor_alarm.note(db_session, "hold", order.id, plant["sales"], reason="자재")  # 같은 쓰기에 두 번 적혔다
    db_session.commit()
    floor_alarm.flush(db_session)
    receivers = [n.target_user_id for n in alarms()]
    assert sorted(receivers) == sorted({plant[k].id for k in ("lead", "lead_b", "cut", "edge", "asm")})  # 다섯 사람, 한 줄씩
    assert len(receivers) == len(set(receivers))
    assert alarms(plant["lead"].id)[0].title == "멈추세요 — 보류됐어요"  # 작업자 글이 먼저(반장 글보다)


# --------------------------------------------------------------------------- #
# ④ 생산 단계가 아니면 넓히지 않는다
# --------------------------------------------------------------------------- #
def test_outside_production_stage_only_the_people_working_hear_it(plant):
    order, client = alarm_order(2), plant["client"]
    login(client, plant["cut"])
    assert mark(client, order, 0, "cut", "take", "none").status_code == 200
    patch_sd(order.id, lambda sd: sd["workflow"].update(stage="CONSTRUCTION"))
    fire("hold", order, plant["sales"], reason="자재")
    assert _receivers() == {plant["cut"].id}  # 작업 중인 사람만 — 반장 · 생산팀 나머지는 안 넓혀진다
    # 대조군: 같은 사람이 같은 일을 하는 생산 단계 주문이면 넓혀진다.
    other = alarm_order(2)
    assert mark(client, other, 0, "cut", "take", "none").status_code == 200
    fire("hold", other, plant["sales"], reason="자재")
    assert {n.target_user_id for n in alarms(order_id=other.id)} == {plant[k].id for k in ("lead", "lead_b", "cut", "edge", "asm")}


# --------------------------------------------------------------------------- #
# ⑤ 띠 · 담당 변경은 그대로
# --------------------------------------------------------------------------- #
def test_release_band_goes_only_to_workers_and_the_widened_stop_just_closes(plant):
    order, client, wire = alarm_order(2), plant["client"], plant["wire"]
    login(client, plant["cut"])
    assert mark(client, order, 0, "cut", "take", "none").status_code == 200
    fire("hold", order, plant["sales"], reason="자재")
    asm_stop = alarms(plant["asm"].id)[0]
    assert asm_stop.notification_type == T.STOP_HOLD and state_of(asm_stop.id).archived_at is None  # 넓혀서 받은 안 누른 멈춤
    wire.sent.clear()
    fire("hold_released", order, plant["sales"])
    assert kinds(plant["cut"].id) == ["STOP_HOLD", "NOTICE_HOLD_RELEASED"]  # 작업하던 사람 = 풀림 띠 받음
    for key in ("lead", "lead_b", "edge", "asm"):  # 넓혀서 받은 사람 = 띠 없음(멈춤 창만 닫힘)
        assert kinds(plant[key].id) == ["STOP_HOLD"], key
    assert state_of(asm_stop.id).archived_at is not None
    assert {"urgent": False, "floor_closed": True, "notification_ids": [asm_stop.id]} in wire.to(plant["asm"].id)
    assert not any(not b.get("urgent") and b.get("notification_type") == T.NOTICE_HOLD_RELEASED for b in wire.to(plant["asm"].id))


def test_hand_over_alarms_are_not_widened(plant):
    order = alarm_order(2)
    give(order, 0, "cut", by=plant["lead"], src=plant["edge"], to=plant["cut"])  # 박엣지의 재단 담당을 이재단에게
    assert kinds(plant["cut"].id) == ["NEW_GIVEN"] and kinds(plant["edge"].id) == ["STOP_TAKEN"]
    assert _receivers() == {plant["cut"].id, plant["edge"].id}  # 반장(누른 사람) · 나머지 생산팀 · 다른 공장 모두 없다
