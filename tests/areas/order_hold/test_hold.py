"""주문이나 제품을 보류하고, 더 기다리고, 푼다."""

from __future__ import annotations

import copy
from typing import Any

import pytest

import foms.areas.drawing_base.service.confirm_partial as new_confirm
import foms.areas.order_rules.service.state_axes as new_axes
import foms.services.orders.drawing_confirm_partial as old_confirm
import foms.services.orders.state_axes as old_axes
from db import db_session
from foms.core.clock import now_utc_naive
from foms.services.order_hold.reasons import STAGE_NAMES
from foms.services.order_hold.scope import ALL, NONE, drop_gone_items, hold_scope
from models import SecurityLog, User
from tests.areas.order_hold.scene import ITEMS, SECRET, SHOE, TEAM_CS, Scene, day, ok
from tests.support.session_login import login_user
from tests.support.users import create_user


# ── 주문 전체 ──
def test_whole_hold_and_release(scene: Scene) -> None:
    shown = ok(scene.hold(memo=SECRET))
    assert shown["hold"] == {
        "scope": "all", "reason": "자재가 안 들어옴", "owner": {**TEAM_CS, "name": "CS팀"}, "check_date": day(7),
        "is_overdue": False, "held_on": day(0), "days": 0, "stage": "PRODUCTION", "items": [], "was_construction_date": "",
        "by_side": "staff", "memo": SECRET, "partner_memo": ""}
    assert (shown["can_hold"], shown["can_change"]) == (False, True)
    assert scene.order.status == "ON_HOLD" and scene.order.erp_stage_code == "PRODUCTION"
    assert scene.sd["production"]["hold"]["active"] and scene.sd["production"]["hold"]["by_name"] == "가짜직원"
    event = scene.events("ORDER_HELD")[0]
    assert event["owner"]["id"] == "CS" and SECRET not in str(event)

    assert ok(scene.free())["hold"] is None
    assert scene.order.status == "PRODUCTION" and not scene.saved["active"]
    assert not scene.sd["production"]["hold"]["active"]
    assert scene.sd["production"]["hold_history"][0]["reason"] == "자재가 안 들어옴"
    logs = {row.action for row in db_session.query(SecurityLog).filter_by(target_id=scene.id)}
    assert {"ORDER_HELD", "ORDER_HOLD_RELEASED"} <= logs


@pytest.mark.parametrize("stage", [stage for stage in STAGE_NAMES if stage != "AS"])
def test_every_stage_can_be_held_and_keeps_its_stage(scene: Scene, stage: str) -> None:
    scene.make(stage)
    shown = scene.show()
    assert shown["can_hold"] and len(shown["reasons"]) == 3
    first = shown["reasons"][0]
    ok(scene.hold(reason=first["text"], owner=first["owner"]))
    assert scene.sd["workflow"]["stage"] == stage and scene.saved["stage"] == stage
    ok(scene.wait())
    ok(scene.free())
    assert scene.order.status == stage


@pytest.mark.parametrize("status", ["AS_RECEIVED", "AS"])
def test_as_keeps_its_status_while_held(scene: Scene, status: str) -> None:
    """출고와 생산의 AS 목록은 상태 글로 주문을 찾는다. 보류했다고 방문할 AS 가 사라지면 안 된다."""
    scene.make("COMPLETED", status=status)
    assert scene.show()["stage"] == "AS"
    ok(scene.hold(reason="부품을 기다림"))
    assert scene.order.status == status and scene.show()["stage"] == "AS"
    assert scene.saved["active"] and scene.show()["hold"]["scope"] == "all"
    assert {axes.read_as_status(scene.order) for axes in (old_axes, new_axes)} != {"NONE"}
    ok(scene.free())
    assert scene.order.status == status


def test_completed_order_cannot_be_held(scene: Scene) -> None:
    scene.make("COMPLETED")
    assert not scene.show()["can_hold"]
    assert scene.hold().status_code == 409 and scene.order.status == "COMPLETED"


# ── 일부 제품 ──
def test_some_items_leave_the_order_running(scene: Scene) -> None:
    shown = ok(scene.hold(items=[SHOE]))
    assert shown["hold"]["scope"] == "some" and shown["hold"]["items"] == ["신발장"]
    assert [item["held"] for item in shown["items"]] == [False, True]
    assert scene.order.status == "PRODUCTION" and old_axes.read_hold(scene.order) == "HELD"
    assert not (scene.sd.get("production") or {}).get("hold")
    assert scene.events("ORDER_HELD")[0]["items"] == ["신발장"]
    ok(scene.free())
    assert scene.order.status == "PRODUCTION" and not scene.saved["active"]


def test_choosing_every_item_is_a_whole_hold(scene: Scene) -> None:
    assert ok(scene.hold(items=[item["uid"] for item in ITEMS]))["hold"]["scope"] == "all"
    assert "items" not in scene.saved


def test_releasing_one_item_of_a_whole_hold_keeps_the_rest(scene: Scene) -> None:
    ok(scene.hold())
    shown = ok(scene.free(items=[ITEMS[0]["uid"]]))
    assert shown["hold"]["items"] == ["신발장"] and shown["hold"]["reason"] == "자재가 안 들어옴"
    assert scene.order.status == "PRODUCTION" and not scene.sd["production"]["hold"]["active"]
    assert scene.events("ORDER_HOLD_ITEMS_RELEASED")[0]["items"] == ["붙박이장"]
    assert ok(scene.free(items=[SHOE]))["hold"] is None


def test_waiting_changes_items_both_ways(scene: Scene) -> None:
    ok(scene.hold(memo="첫 메모"))
    shown = ok(scene.wait(items=[SHOE]))
    assert (shown["hold"]["scope"], shown["hold"]["check_date"], shown["hold"]["memo"]) == ("some", day(14), "첫 메모")
    assert scene.order.status == "PRODUCTION" and not scene.sd["production"]["hold"]["active"]
    shown = ok(scene.wait(items=[item["uid"] for item in ITEMS], memo=""))
    assert (shown["hold"]["scope"], shown["hold"]["memo"]) == ("all", "")
    assert scene.order.status == "ON_HOLD" and scene.sd["production"]["hold"]["active"]
    assert len(scene.events("ORDER_HOLD_CHANGED")) == 2
    ok(scene.free())
    assert scene.order.status == "PRODUCTION"


def test_old_items_without_uid_get_one(scene: Scene) -> None:
    scene.make(items=[{"product_name": "붙박이장"}, {"product_name": "신발장"}])
    assert [item["ref"] for item in scene.show()["items"]] == ["idx:0", "idx:1"]
    assert ok(scene.hold(items=["idx:1"]))["hold"]["items"] == ["신발장"]
    assert scene.saved["items"] == [scene.sd["items"][1]["uid"]]


def test_cancelled_item_is_not_counted(scene: Scene) -> None:
    scene.make(items=[*ITEMS, {"uid": "3" * 36, "product_name": "화장대", "cancel": {"reason": "other"}}])
    assert [item["name"] for item in scene.show()["items"]] == ["붙박이장", "신발장"]
    assert scene.hold(items=["3" * 36]).status_code == 400
    assert ok(scene.hold(items=[item["uid"] for item in ITEMS]))["hold"]["scope"] == "all"


# ── 제품이 없어진 뒤 ──
@pytest.mark.parametrize("confirm", [old_confirm, new_confirm], ids=["옛 코드", "새 코드"])
def test_cancelling_the_held_item_ends_the_hold(scene: Scene, confirm: Any) -> None:
    ok(scene.hold(items=[SHOE]))
    sd = copy.deepcopy(scene.sd)
    plan = confirm.plan_partial_confirm(sd, None, [{"uid": SHOE, "reason": "customer_request"}]
                                        if "customer_request" in confirm.CANCEL_REASONS
                                        else [{"uid": SHOE, "reason": "other", "note": "시험"}])
    confirm.apply_partial_confirm(sd, plan, actor_user_id=1, at_iso=now_utc_naive().isoformat())
    assert hold_scope(sd) == NONE and sd["workflow"]["hold"]["released_at"]


def test_gone_items_leave_the_list() -> None:
    sd = {"workflow": {"hold": {"active": True, "items": ["a", "b"]}}, "items": [{"uid": "a"}, {"uid": "c"}]}
    drop_gone_items(sd)
    assert sd["workflow"]["hold"]["items"] == ["a"]
    whole = {"workflow": {"hold": {"active": True}}, "items": []}
    drop_gone_items(whole)
    assert hold_scope(whole) == ALL


# ── 까닭 없는 옛 보류 ──
@pytest.mark.parametrize("workflow", [
    {"stage": "PRODUCTION"}, {"stage": "PRODUCTION", "hold": {"active": False}}, {}, {"stage": "ON_HOLD"}])
def test_old_hold_without_reason_is_shown_and_released(scene: Scene, workflow: dict[str, Any]) -> None:
    scene.make(status="ON_HOLD", workflow=workflow)
    shown = scene.show()
    assert shown["hold"]["scope"] == "all" and shown["hold"]["reason"] == "" and shown["hold"]["owner"] is None
    assert shown["can_change"]
    assert ok(scene.free())["hold"] is None
    assert scene.order.status == ("PRODUCTION" if workflow.get("stage") == "PRODUCTION" else "RECEIVED")
    assert len(scene.events("ORDER_HOLD_RELEASED")) == 1


def test_old_hold_can_wait_and_narrow_to_one_item(scene: Scene) -> None:
    scene.make(status="ON_HOLD")
    assert ok(scene.wait())["hold"]["check_date"] == day(14)
    assert ok(scene.wait(items=[SHOE]))["hold"]["scope"] == "some"
    assert scene.order.status == "PRODUCTION"


@pytest.mark.parametrize("reason", ["", "자재 확인"])
def test_factory_hold_without_owner_or_date(scene: Scene, reason: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """스위치를 켜기 전에 공장에서 건 보류에는 까닭만 있다. 확인 담당과 날짜가 비어도 읽고 바꾸고 풀 수 있어야 한다."""
    for step in (lambda: scene.wait(), lambda: scene.wait(items=[SHOE]), lambda: scene.free(items=[SHOE]), lambda: scene.free()):
        scene.make()
        scene.who = create_user(f"lead{scene.id}", "가짜관리자", role="ADMIN", team=None, hash_password=False, returns="id")
        login_user(scene.client, db_session.get(User, scene.who))
        monkeypatch.setenv("FOMS_ORDER_HOLD", "0")
        held = scene.client.post(f"/api/orders/{scene.id}/production/hold", json={"active": True, "reason": reason})
        monkeypatch.setenv("FOMS_ORDER_HOLD", "1")
        assert held.status_code == 200, held.get_json()
        hold = scene.show()["hold"]
        assert (hold["scope"], hold["reason"], hold["owner"], hold["check_date"]) == ("all", reason, None, "")
        ok(step())
        if scene.show()["hold"]:
            ok(scene.free())
        assert scene.order.status == "PRODUCTION" and not scene.sd["production"]["hold"]["active"]


# ── 시공일 ──
def test_construction_date_is_cleared_and_set_back(scene: Scene) -> None:
    assert scene.show()["construction"] == {
        "date": day(10), "can_clear": True, "why_not_clear": "", "can_set": True}
    shown = ok(scene.hold(construction="clear"))
    assert shown["hold"]["was_construction_date"] == day(10) and shown["construction"]["date"] == ""
    assert scene.order.erp_construction_date is None
    ok(scene.free(construction_date=day(20)))
    assert scene.order.erp_construction_date == day(20)
    assert scene.sd["schedule"]["construction"] == {"date": day(20), "time": "오전"}


def test_releasing_an_item_moves_only_its_date(scene: Scene) -> None:
    ok(scene.hold(items=[SHOE]))
    ok(scene.free(construction_date=day(20)))
    assert scene.sd["schedule"]["construction"]["date"] == day(10)
    assert [item.get("construction_date") for item in scene.sd["items"]] == [None, day(20)]


def test_screen_is_told_why_the_date_cannot_be_cleared(scene: Scene) -> None:
    split = [{**ITEMS[0], "construction_date": day(10)}, {**ITEMS[1], "construction_date": day(12)}]
    for more, word in (({"items": split}, "제품마다"), ({"date": ""}, "정하지 않은"), ({"date": day(-1)}, "지났습니다"),
                       ({"stage": "COMPLETED", "status": "AS_RECEIVED"}, "AS")):
        scene.make(**more)
        construction = scene.show()["construction"]
        assert not construction["can_clear"] and word in construction["why_not_clear"]
        answer = scene.hold(construction="clear")
        assert (answer.status_code, answer.get_json()["error"]) == (400, construction["why_not_clear"])


def test_same_date_is_left_alone(scene: Scene) -> None:
    scene.make(date=day(-3))
    assert not scene.show()["construction"]["can_clear"]
    ok(scene.hold())
    ok(scene.free(construction_date=day(-3)))
    assert scene.order.erp_construction_date == day(-3)


def test_dates_that_cannot_be_used(scene: Scene) -> None:
    assert scene.hold(items=[SHOE], construction="clear").status_code == 400
    ok(scene.hold(items=[SHOE]))
    assert scene.free(construction_date=day(-1)).status_code == 400
    assert scene.free(construction_date="").status_code == 400
    assert scene.saved["active"]


# ── 틀린 값과 동시에 바꾸기 ──
@pytest.mark.parametrize("wrong", [
    {"reason": " "}, {"reason": "가" * 61}, {"reason": 3}, {"owner": None}, {"owner": {"kind": "team", "id": "SHIPMENT"}},
    {"check_date": None}, {"check_date": "내일"}, {"check_date": day(0)}, {"items": []}, {"items": ["없는 제품"]},
    {"items": SHOE}, {"memo": "가" * 101}, {"construction": "later"}, {"version": None}, {"version": "1"}])
def test_wrong_values_are_refused(scene: Scene, wrong: dict[str, Any]) -> None:
    assert scene.hold(**wrong).status_code == 400
    assert scene.order.status == "PRODUCTION" and "hold" not in scene.sd["workflow"]


def test_someone_else_changed_first(scene: Scene) -> None:
    stale = scene.order.mutation_version
    ok(scene.hold(reason="먼저 건 보류"))
    for answer in (scene.hold(version=stale), scene.hold(), scene.wait(version=stale), scene.free(version=stale)):
        body = answer.get_json()
        assert (answer.status_code, body["code"]) == (409, "HOLD_CHANGED")
        assert body["data"]["hold"]["reason"] == "먼저 건 보류"
    ok(scene.free())
    assert scene.free().status_code == 409 and scene.wait().status_code == 409


def test_switch_off_hides_everything(scene: Scene, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("FOMS_ORDER_HOLD")
    for who in (scene.staff, scene.partner):
        scene.who = who
        for answer in (scene.call("get"), scene.hold(), scene.wait(), scene.free()):
            assert answer.status_code == 404
    assert scene.order.status == "PRODUCTION"
