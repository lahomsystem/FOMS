"""보류한 주문을 넘기는 길마다 먼저 묻는지, 고른 대로 되는지, 스위치를 끄면 전과 같은지 본다. 옛 코드와 새 코드 둘 다 본다."""

from __future__ import annotations

from typing import Any

import pytest
from sqlalchemy import event
from sqlalchemy.orm import Session

from db import db_session
from foms.platform.area_switch import uses_new
from models import OrderEvent, SecurityLog
from tests.areas.order_hold.moves import PARTNER_WAYS, WAYS, Way, go, make
from tests.areas.order_hold.scene import SECRET, SHOE, Scene

EVERY_WAY = WAYS + PARTNER_WAYS
by_name = {"ids": lambda way: way.name}
#: 주문이 끝나는 길. 무엇을 골라도 보류가 끝난다.
ENDING = tuple(way for way in WAYS if way.to == "COMPLETED")
GOING_ON = tuple(way for way in EVERY_WAY if way.to != "COMPLETED")
START_MADE = next(way for way in WAYS if way.name == "제작 완료")
CS_DONE = next(way for way in WAYS if way.name == "CS 완료")
SIMPLE = WAYS[0]


def _left(scene: Scene) -> tuple[Any, ...]:
    """주문에 남은 것. 묻기만 했으면 앞뒤가 같아야 한다."""
    order = scene.order
    return order.status, order.erp_stage_code, order.structured_data, order.mutation_version, len(scene.events("ORDER_HOLD_KEPT"))


def _asked(answer: Any) -> dict[str, Any]:
    body = answer.get_json()
    assert (answer.status_code, body["code"], body["success"]) == (409, "HOLD_CONFIRM", False), body
    return body["data"]


def _went(scene: Scene, way: Way, answer: Any) -> None:
    assert answer.status_code == 200, answer.get_json()
    if way.name.endswith("(엔진을 안 거침)"):  # ERP 주문이 아니면 상태 글만 바뀌고, 보류한 채면 그 글도 '보류'로 남는다
        assert scene.order.status in (way.to, "ON_HOLD")
    else:
        assert scene.order.erp_stage_code == way.to


def test_both_codes_are_seen(app: Any, code: str) -> None:
    with app.test_request_context():
        seen = {uses_new(area) for area in ("order_stage", "order_field", "order_rules", "production_base", "production_steps", "remake", "as_visits")}
    assert seen == {code == "새 코드"}


@pytest.mark.usefixtures("code")
@pytest.mark.parametrize("way", EVERY_WAY, **by_name)
def test_asks_first_and_changes_nothing(scene: Scene, way: Way) -> None:
    make(scene, way)
    assert scene.hold(memo=SECRET).status_code == 200
    before = _left(scene)
    answer = go(scene, way)
    data = _asked(answer)
    assert _left(scene) == before
    assert (data["order_id"], data["hold"]["reason"], data["next_stage"]) == (scene.id, "자재가 안 들어옴", way.asks_as or way.to)
    assert (data["can_release"], data["completes"]) == (not way.by_partner, way.to == "COMPLETED")
    assert (SECRET in answer.get_data(as_text=True)) is False if way.by_partner else data["hold"]["memo"] == SECRET


@pytest.mark.usefixtures("code")
@pytest.mark.parametrize("way", GOING_ON, **by_name)
def test_goes_on_while_held(scene: Scene, way: Way) -> None:
    make(scene, way)
    scene.hold()
    _went(scene, way, go(scene, way, hold_choice="keep"))
    assert (scene.order.status, scene.saved["active"], scene.saved["reason"]) == ("ON_HOLD", True, "자재가 안 들어옴")
    [kept] = scene.events("ORDER_HOLD_KEPT")
    assert (kept["reason"], kept["stage"], kept["next_stage"]) == ("자재가 안 들어옴", way.stage, way.asks_as or way.to)
    assert not scene.events("ORDER_HOLD_RELEASED")


@pytest.mark.usefixtures("code")
@pytest.mark.parametrize("way", WAYS, **by_name)
def test_ends_hold_and_goes_on(scene: Scene, way: Way) -> None:
    make(scene, way)
    scene.hold()
    _went(scene, way, go(scene, way, hold_choice="release"))
    assert scene.order.status != "ON_HOLD" and scene.saved["active"] is False
    assert len(scene.events("ORDER_HOLD_RELEASED")) == 1 and not scene.events("ORDER_HOLD_KEPT")


@pytest.mark.usefixtures("code")
@pytest.mark.parametrize("choice", ["keep", "release"])
@pytest.mark.parametrize("way", ENDING, **by_name)
def test_finishing_the_order_ends_hold(scene: Scene, way: Way, choice: str) -> None:
    make(scene, way)
    scene.hold(scope="items", items=[SHOE])
    assert _asked(go(scene, way))["hold"]["items"] == ["신발장"]
    _went(scene, way, go(scene, way, hold_choice=choice))
    assert scene.saved["active"] is False
    [released] = scene.events("ORDER_HOLD_RELEASED")
    assert released["items"] == ["신발장"]


@pytest.mark.usefixtures("code")
@pytest.mark.parametrize("way", PARTNER_WAYS, **by_name)
def test_partner_cannot_end_our_hold(scene: Scene, way: Way) -> None:
    make(scene, way)
    scene.hold(memo=SECRET)
    before = _left(scene)
    answer = go(scene, way, hold_choice="release")
    assert (answer.status_code, answer.get_json()["code"]) == (403, "HOLD_RELEASE_DENIED")
    assert _left(scene) == before


@pytest.mark.usefixtures("code")
@pytest.mark.parametrize("way", EVERY_WAY, **by_name)
def test_nothing_new_without_hold(scene: Scene, way: Way) -> None:
    make(scene, way)
    _went(scene, way, go(scene, way))
    assert not scene.events("ORDER_HOLD_KEPT") and not scene.events("ORDER_HOLD_RELEASED")


@pytest.mark.usefixtures("code")
@pytest.mark.parametrize("way", EVERY_WAY, **by_name)
def test_switched_off_is_as_before(scene: Scene, way: Way, monkeypatch: pytest.MonkeyPatch) -> None:
    """막던 길은 그대로 막고, 막지 않던 길은 묻지도 이력을 남기지도 않는다."""
    make(scene, way)
    scene.hold()
    monkeypatch.delenv("FOMS_ORDER_HOLD")
    answer = go(scene, way)
    body = answer.get_json()
    if way.blocks_when_off:
        assert answer.status_code == 409 and "HOLD_ACTIVE" in answer.get_data(as_text=True), body
        assert scene.order.erp_stage_code == way.stage
    else:
        _went(scene, way, answer)
    assert "HOLD_CONFIRM" not in answer.get_data(as_text=True)
    assert not scene.events("ORDER_HOLD_KEPT") and not scene.events("ORDER_HOLD_RELEASED")


@pytest.mark.usefixtures("code")
def test_unknown_choice_is_refused(scene: Scene) -> None:
    make(scene, SIMPLE)
    scene.hold()
    answer = go(scene, SIMPLE, hold_choice="later")
    assert (answer.status_code, answer.get_json()["code"]) == (400, "HOLD_CHOICE_INVALID")
    assert scene.order.erp_stage_code == "RECEIVED"


@pytest.mark.usefixtures("code")
def test_factory_button_of_old_screen_still_ends_hold(scene: Scene) -> None:
    make(scene, START_MADE)
    scene.hold()
    _went(scene, START_MADE, go(scene, START_MADE, release_hold=True))
    assert scene.saved["active"] is False


@pytest.mark.usefixtures("code")
@pytest.mark.parametrize("way", WAYS, **by_name)
def test_hold_stays_when_the_move_fails(scene: Scene, way: Way) -> None:
    """풀고 넘기기를 골랐어도, 마지막에 저장이 안 되면 보류는 그대로다."""
    make(scene, way)
    scene.hold()
    before = _left(scene)

    def fail(session: Session) -> None:
        if session.query(OrderEvent).filter_by(event_type="ORDER_HOLD_RELEASED").count():  # 보류를 푼 저장만 실패시킨다
            raise RuntimeError("저장 실패")

    event.listen(Session, "before_commit", fail)
    try:
        answer = go(scene, way, hold_choice="release")
    finally:
        event.remove(Session, "before_commit", fail)
    assert answer.status_code >= 500 and _left(scene) == before
    assert not scene.events("ORDER_HOLD_RELEASED")


@pytest.mark.usefixtures("code")
def test_asking_is_not_logged_as_error(scene: Scene) -> None:
    make(scene, CS_DONE)
    scene.hold()
    logs = db_session.query(SecurityLog).count()
    _asked(go(scene, CS_DONE))
    assert db_session.query(SecurityLog).count() == logs


@pytest.mark.usefixtures("code")
@pytest.mark.parametrize("path", ["/api/update_order_status", "/api/update_order_field"])
def test_choosing_hold_asks_for_a_reason(scene: Scene, path: str, monkeypatch: pytest.MonkeyPatch) -> None:
    make(scene, SIMPLE)
    body = {"order_id": scene.id, "status": "ON_HOLD", "field": "status", "value": "ON_HOLD"}
    answer = scene.client.post(path, json=body)
    assert (answer.status_code, answer.get_json()["code"]) == (409, "HOLD_REASON_NEEDED")
    assert scene.order.status == "RECEIVED"
    monkeypatch.delenv("FOMS_ORDER_HOLD")
    assert scene.client.post(path, json=body).status_code == 200
    assert scene.order.status == "ON_HOLD"
