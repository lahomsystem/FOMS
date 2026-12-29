"""보류하거나 풀 때 누구에게 어떤 알림이 가는지. 옛 코드와 새 코드 둘 다 본다."""

from __future__ import annotations

import datetime
from typing import Any

import pytest

from db import db_session
from foms.services.order_hold import tell as tell_module
from foms.services.production import floor_alarm_text
from models import OrderFreelancerLink, User
from tests.areas.order_hold.moves import SHEETS, TWO_SHEETS, WAYS, go, make
from tests.areas.order_hold.notices import add_people, dead, forget, told
from tests.areas.order_hold.scene import ITEMS, SECRET, SHOE, Scene, day, ok
from tests.areas.order_hold.test_who_can import _add_freelancer
from tests.support.confirm_seed import DEFAULT_DRAWING_KEY
from tests.support.production_factory_seed import put_mark
from tests.support.production_part_claim_seed import Person, Seed
from tests.support.users import create_user

pytestmark = pytest.mark.usefixtures("code", "people")
STOP, GO_ON = floor_alarm_text.STOP_HOLD, floor_alarm_text.NOTICE_HOLD_RELEASED


@pytest.fixture
def people(scene: Scene, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FOMS_PRODUCTION_FLOOR_ALARM", "on")
    add_people()


def _words(iso: str) -> str:
    date = datetime.date.fromisoformat(iso)
    return f"{date.month}월 {date.day}일"


def _by_partner(scene: Scene, stage: str, **more: Any) -> None:
    """협력사 주문을 만들고 협력사가 보류한다."""
    scene.make(stage, org="가상가구")
    scene.who = scene.partner
    owner = {"kind": "partner", "id": scene.orgs["가상가구"]}
    ok(scene.hold(**{"reason": "고객이 시공을 미룸", "owner": owner, "memo": SECRET, **more}))


@pytest.mark.parametrize("stage, team", [
    ("MEASURE", {"staff", "cs2"}), ("DRAWING", {"drawer"}), ("CONFIRM", {"staff", "cs2"}), ("CONSTRUCTION", {"shipper"})])
def test_partner_tells_the_team_of_that_stage(scene: Scene, stage: str, team: set[str]) -> None:
    _by_partner(scene, stage)
    [held] = told()
    assert (held.kind, held.to, held.title) == ("ORDER_HOLD_ON", team, "주문 보류 — 홍길동")
    assert held.text == (f"가상가구에서 홍길동 고객 주문(#{scene.id})을 보류했습니다. 까닭: 고객이 시공을 미룸."
                         f" {_words(day(7))}에 다시 확인합니다(담당: 가상가구).")
    forget()
    ok(scene.wait())
    assert told() == []
    ok(scene.free())
    [freed] = told()
    assert (freed.kind, freed.to) == ("ORDER_HOLD_OFF", team)
    assert freed.text == f"가상가구에서 홍길동 고객 주문(#{scene.id})의 보류를 풀었습니다."


def test_our_own_release_tells_the_team_of_that_stage(scene: Scene) -> None:
    """직원의 보류 풀기 창에는 그 단계를 맡은 팀에 알린다고 적혀 있다. 보류할 때는 그런 말이 없다."""
    scene.make("DRAWING")
    assert scene.show()["stage_team"] == "도면팀"
    ok(scene.hold())
    assert told() == []
    ok(scene.free())
    [freed] = told()
    assert (freed.kind, freed.to) == ("ORDER_HOLD_OFF", {"drawer"}) and freed.text.startswith("가짜직원 님이 홍길동")


@pytest.mark.parametrize("stage, org, name", [("CONSTRUCTION", None, "출고팀"), ("CONFIRM", "가상가구", "CS팀"), ("CONFIRM", None, "영업팀")])
def test_the_dialog_names_who_is_told(scene: Scene, stage: str, org: Any, name: str) -> None:
    scene.make(stage, org=org)
    assert scene.show()["stage_team"] == name


def test_freelancer_is_told_like_a_partner(scene: Scene) -> None:
    free_id = _add_freelancer("가짜프리")
    number = scene.make("DRAWING", parties={"customer": {"name": "홍길동"}, "manager": {"name": "가짜프리"}})
    scene.order.manager_name = "가짜프리"
    if not db_session.query(OrderFreelancerLink).filter_by(order_id=number, user_id=free_id).count():
        db_session.add(OrderFreelancerLink(order_id=number, user_id=free_id, relation="MANAGER_PRIMARY"))
    db_session.commit()
    scene.who = free_id
    ok(scene.hold(owner={"kind": "user", "id": free_id}))
    [held] = told()
    assert held.to == {"drawer"} and held.text.startswith("가짜프리 님이 홍길동 고객 주문")


def test_wish_date_goes_to_shipping_and_moves_nothing(scene: Scene) -> None:
    _by_partner(scene, "DRAWING")
    forget()
    ok(scene.free(wish_date=day(30)))
    wish, freed = told()
    assert (wish.kind, wish.to) == ("PARTNER_CONSTRUCTION_REQUESTED", {"shipper"})
    assert f"희망 시공일을 {_words(day(30))}로 적었습니다. 지금 시공일은 {_words(day(10))} 그대로입니다." in wish.text
    assert freed.to == {"drawer"} and scene.order.erp_construction_date == day(10)


def test_wish_date_on_a_construction_order_is_one_notice(scene: Scene) -> None:
    _by_partner(scene, "CONSTRUCTION")
    forget()
    ok(scene.free(wish_date=day(30)))
    [wish] = told()
    assert wish.to == {"shipper"} and "보류를 풀면서" in wish.text


def _making(scene: Scene, key: str) -> None:
    """생산팀 한 사람이 이 도면을 만드는 중이다."""
    maker = db_session.query(User).filter_by(username="maker").one()
    put_mark(Seed(scene.id, (key,)), 0, "cut", "NEED", Person(maker.id, "maker", "STAFF", maker.name))


def _alarms(kind: str) -> list[set[str]]:
    return [row.to for row in told() if row.kind == kind]


def test_production_rings_the_floor_once(scene: Scene) -> None:
    scene.make("PRODUCTION", **TWO_SHEETS)
    _making(scene, SHEETS[1])
    ok(scene.hold())
    assert sorted(map(list, _alarms(STOP))) == [["lead"], ["maker"]] and len(told()) == 2
    ok(scene.free())
    assert _alarms(GO_ON) == [{"maker"}]
    assert [row.to for row in told()[3:]] == [{"lead"}], "알람을 못 받은 생산팀 사람은 종 알림으로 받는다"


@pytest.mark.parametrize("item, is_stopped", [(SHOE, False), (ITEMS[0]["uid"], True)])
def test_only_who_makes_the_held_item_is_stopped(scene: Scene, item: str, is_stopped: bool) -> None:
    """신발장을 보류했는데 붙박이장을 만들던 사람에게 멈추라고 하지 않는다. 일부 제품이 보류됐다고만 알린다."""
    scene.make("PRODUCTION", **TWO_SHEETS)
    _making(scene, SHEETS[0])
    ok(scene.hold(items=[item]))
    [title] = [row.title for row in told() if row.to == {"maker"}]
    assert title.startswith("멈추세요") == is_stopped and "일부 제품" in title


def test_production_tells_each_person_once_when_a_partner_holds(scene: Scene) -> None:
    create_user("office", "가짜사무", team="PRODUCTION", hash_password=False)
    _by_partner(scene, "PRODUCTION")
    assert [(row.kind, row.to) for row in told()] == [(STOP, {"lead"}), (STOP, {"maker"}), ("ORDER_HOLD_ON", {"office"})]


def test_some_items_are_named(scene: Scene) -> None:
    ok(scene.hold(items=[SHOE]))
    stop = told()[0]
    assert "일부 제품" in stop.title + stop.text and "보류한 제품: 신발장." in stop.text
    forget()
    _by_partner(scene, "DRAWING", items=[SHOE])
    [held] = told()
    assert "에서 신발장만 보류했습니다." in held.text


def test_partly_released_names_what_still_waits(scene: Scene) -> None:
    _by_partner(scene, "DRAWING")
    forget()
    ok(scene.free(items=[SHOE]))
    [freed] = told()
    assert freed.text.endswith("에서 신발장만 보류를 풀었습니다. 아직 보류 중인 제품: 붙박이장.")


def test_released_while_moving_on_rings_once(scene: Scene) -> None:
    way = next(way for way in WAYS if way.name == "제작 시작(이미 생산 단계)")
    make(scene, way)
    _making(scene, DEFAULT_DRAWING_KEY)
    ok(scene.hold())
    assert go(scene, way).status_code == 409 and _alarms(GO_ON) == []
    assert go(scene, way, hold_choice="release").status_code == 200
    assert _alarms(GO_ON) == [{"maker"}]
    assert not [row for row in told() if row.kind.startswith("ORDER_HOLD")]


def test_memo_is_never_in_a_notice(scene: Scene) -> None:
    for stage in ("DRAWING", "PRODUCTION"):
        _by_partner(scene, stage)
        ok(scene.wait(memo=SECRET))
        ok(scene.free(wish_date=day(30)))
        scene.who = scene.staff
        ok(scene.hold(memo=SECRET))
        ok(scene.free())
    assert told() and not [row for row in told() if SECRET in row.title + row.text]


def test_unsaved_hold_tells_no_one(scene: Scene, monkeypatch: pytest.MonkeyPatch) -> None:
    scene.make("DRAWING", org="가상가구")
    scene.who = scene.partner
    owner, version = {"kind": "partner", "id": scene.orgs["가상가구"]}, scene.order.mutation_version
    scene.client.application.config["PROPAGATE_EXCEPTIONS"] = False
    with monkeypatch.context() as patch:
        patch.setattr(type(db_session()), "commit", dead)
        assert scene.call("post", reason="까닭", owner=owner, check_date=day(7), version=version).status_code >= 400
    db_session.rollback()
    assert scene.order.status == "DRAWING" and told() == []


def test_hold_stays_when_the_notice_fails(scene: Scene, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(tell_module, "add_rows", dead)
    _by_partner(scene, "DRAWING")
    assert scene.order.status == "ON_HOLD" and told() == []


def test_notice_stays_when_the_phone_push_fails(scene: Scene, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(tell_module, "enqueue_push_for_notification", dead)
    _by_partner(scene, "DRAWING")
    assert [row.to for row in told()] == [{"drawer"}]


def test_switched_off_adds_nothing(scene: Scene, monkeypatch: pytest.MonkeyPatch) -> None:
    ok(scene.hold())
    forget()
    monkeypatch.setenv("FOMS_ORDER_HOLD", "0")
    assert scene.client.post(f"/api/orders/{scene.id}/production/start", json={}).status_code >= 400
    assert told() == []
