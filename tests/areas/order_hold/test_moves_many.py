"""여러 주문을 한꺼번에 바꾸는 길, 물음 창을 띄울 수 없는 화면, 묻지 않아야 하는 일."""

from __future__ import annotations

import copy
from typing import Any

import pytest

from db import db_session
from foms.core.order_doc import editing
from models import Order
from tests.areas.order_hold.moves import FIRST, WAYS, go, make, sign_in
from tests.areas.order_hold.scene import SHOE, Scene, day, ok

pytestmark = pytest.mark.usefixtures("code")
MANY, FORCE_MANY = "/api/bulk_update_order_status", "/api/orders/workflow/stage-override/bulk"
BY_NAME = {way.name: way for way in WAYS}


def _two(scene: Scene, stage: str = "RECEIVED") -> tuple[int, int]:
    """관리자로 들어가 주문 둘을 만든다. 뒤의 것만 보류한다."""
    free = make(scene, BY_NAME["상태 바꾸기"]._replace(stage=stage))
    held = make(scene, BY_NAME["상태 바꾸기"]._replace(stage=stage))
    assert scene.hold().status_code == 200
    return free, held


def _stage(order_id: int) -> str:
    db_session.expire_all()
    return db_session.get(Order, order_id).erp_stage_code


def _post(scene: Scene, path: str, **body: Any) -> tuple[int, dict[str, Any]]:
    answer = scene.client.post(path, json=body)
    return answer.status_code, answer.get_json()


@pytest.mark.parametrize("choice", ["keep", "release"])
def test_many_leave_out_the_held_ones(scene: Scene, choice: str) -> None:
    free, held = _two(scene)
    status, body = _post(scene, MANY, order_ids=[free, held], status="MEASURE")
    assert status == 200 and body["success"] is True
    [left] = body["blocked_hold"]
    assert (left["order_id"], left["hold"]["reason"], left["can_release"]) == (held, "자재가 안 들어옴", True)
    assert (_stage(free), _stage(held)) == ("MEASURE", "RECEIVED")
    status, body = _post(scene, MANY, order_ids=[left["order_id"]], status="MEASURE", hold_choice=choice)
    assert status == 200 and "blocked_hold" not in body
    assert (_stage(held), scene.saved["active"]) == ("MEASURE", choice == "keep")


@pytest.mark.parametrize("choice", ["keep", "release"])
def test_forcing_many_leaves_out_the_held_ones(scene: Scene, choice: str) -> None:
    free, held = _two(scene, "DRAWING")
    ask = {"to_stage": "PRODUCTION", "reason": "시험입니다", "confirm": True}
    status, body = _post(scene, FORCE_MANY, order_ids=[free, held], **ask)
    assert status == 200, body
    assert [left["order_id"] for left in body["data"]["blocked_hold"]] == [held]
    assert (_stage(free), _stage(held)) == ("PRODUCTION", "DRAWING")
    status, body = _post(scene, FORCE_MANY, order_ids=[held], hold_choice=choice, **ask)
    assert status == 200 and "blocked_hold" not in body["data"], body
    assert (_stage(held), scene.saved["active"]) == ("PRODUCTION", choice == "keep")


@pytest.mark.parametrize("path", [MANY, FORCE_MANY])
def test_many_all_held(scene: Scene, path: str) -> None:
    _, held = _two(scene)
    status, body = _post(scene, path, order_ids=[held], status="MEASURE", to_stage="MEASURE", reason="시험입니다", confirm=True)
    left = body.get("blocked_hold") or body["data"]["blocked_hold"]
    assert (status, body["code"], body["success"], [one["order_id"] for one in left]) == (409, "HOLD_CONFIRM", False, [held])
    assert _stage(held) == "RECEIVED"


@pytest.mark.parametrize("path", [MANY, FORCE_MANY])
def test_many_switched_off_is_as_before(scene: Scene, path: str, monkeypatch: pytest.MonkeyPatch) -> None:
    free, held = _two(scene)
    monkeypatch.delenv("FOMS_ORDER_HOLD")
    status, body = _post(scene, path, order_ids=[free, held], status="MEASURE", to_stage="MEASURE", reason="시험입니다", confirm=True)
    assert status == 200 and "blocked_hold" not in str(body), body
    changed = {db_session.get(Order, order_id).status for order_id in (free, held)}
    assert changed == {"MEASURE"} if path == MANY else _stage(held) == "MEASURE"


def test_many_cannot_become_hold_at_once(scene: Scene, monkeypatch: pytest.MonkeyPatch) -> None:
    order_id = make(scene, BY_NAME["상태 바꾸기"])
    status, body = _post(scene, MANY, order_ids=[order_id], status="ON_HOLD")
    assert (status, body["code"], scene.order.status) == (409, "HOLD_REASON_NEEDED", "RECEIVED")
    monkeypatch.delenv("FOMS_ORDER_HOLD")
    assert _post(scene, MANY, order_ids=[order_id], status="ON_HOLD")[0] == 200
    assert scene.order.status == "ON_HOLD"


def _list_page(scene: Scene, action: str, *order_ids: int) -> str:
    """목록 화면의 [일괄 작업]을 누르고, 그 뒤에 보이는 화면을 준다."""
    form = {"action": action, "selected_order": [str(order_id) for order_id in order_ids]}
    return scene.client.post("/bulk_action", data=form, follow_redirects=True).get_data(as_text=True)


def test_list_page_tells_which_were_left(scene: Scene, monkeypatch: pytest.MonkeyPatch) -> None:
    free, held = _two(scene)
    page = _list_page(scene, "status_MEASURE", free, held)
    assert f"보류 중인 주문 1건은 상태를 바꾸지 않았습니다(#{held})" in page
    assert (db_session.get(Order, free).status, scene.order.status) == ("MEASURE", "ON_HOLD")
    assert "보류는 까닭을 적어야 합니다." in _list_page(scene, "status_ON_HOLD", free)
    assert db_session.get(Order, free).status == "MEASURE"
    monkeypatch.delenv("FOMS_ORDER_HOLD")
    _list_page(scene, "status_MEASURE", held)
    _list_page(scene, "status_ON_HOLD", free)
    db_session.expire_all()
    assert (db_session.get(Order, held).status, db_session.get(Order, free).status) == ("MEASURE", "ON_HOLD")


def _edit_form(scene: Scene, **form: str) -> str:
    return scene.client.post(f"/edit/{scene.id}", data=form, follow_redirects=True).get_data(as_text=True)


def test_edit_form_keeps_the_status_and_saves_the_rest(scene: Scene) -> None:
    make(scene, BY_NAME["상태 바꾸기"])
    scene.hold()
    page = _edit_form(scene, status="MEASURE", notes="고친 비고")
    assert "보류 중인 주문이라 주문 상태는 그대로 두고 나머지만 저장했습니다." in page
    assert (scene.order.status, scene.order.notes, scene.saved["active"]) == ("ON_HOLD", "고친 비고", True)
    _edit_form(scene, status="MEASURE", hold_choice="release")
    assert (scene.order.status, scene.saved["active"]) == ("MEASURE", False)
    assert "보류는 주문의 [보류] 단추로 해 주세요." in _edit_form(scene, status="ON_HOLD")
    assert scene.order.status == "MEASURE"


def test_edit_form_switched_off_is_as_before(scene: Scene, monkeypatch: pytest.MonkeyPatch) -> None:
    make(scene, BY_NAME["상태 바꾸기"])
    monkeypatch.delenv("FOMS_ORDER_HOLD")
    _edit_form(scene, status="ON_HOLD")
    assert scene.order.status == "ON_HOLD"
    _edit_form(scene, status="MEASURE")
    assert scene.order.status == "MEASURE"


def test_saving_a_measure_date_moves_the_stage_while_held(scene: Scene) -> None:
    """주문서 저장이 단계를 저절로 옮길 때는 물어볼 수 없다. 저장도 되고 보류도 남는다."""
    make(scene, BY_NAME["상태 바꾸기"],
         parties={"customer": {"name": "홍길동", "phone": "010-0000-0000"}}, site={"address_full": "서울 어딘가"})
    scene.hold()
    sd = copy.deepcopy(scene.sd)
    sd["schedule"]["measurement"] = {"date": day(3), "time": "오전"}
    answer = scene.client.put(f"/api/orders/{scene.id}/structured", json={"structured_data": sd})
    assert answer.status_code == 200, answer.get_json()
    assert (scene.order.erp_stage_code, scene.order.status, scene.saved["active"]) == ("MEASURE", "ON_HOLD", True)
    assert len(scene.events("ORDER_HOLD_KEPT")) == 1


@pytest.mark.parametrize("name", [way.name for way in WAYS if "(엔진을 안 거침)" not in way.name])
def test_items_only_hold_goes_on_too(scene: Scene, name: str) -> None:
    """제품 하나만 보류해도 묻고, 보류한 채 넘기면 그 제품만 계속 보류다."""
    way = BY_NAME[name]
    make(scene, way)
    ok(scene.hold(scope="items", items=[SHOE]))
    asked = go(scene, way)
    assert (asked.status_code, asked.get_json()["code"]) == (409, "HOLD_CONFIRM")
    assert go(scene, way, hold_choice="keep").status_code == 200
    assert scene.order.erp_stage_code == way.to and scene.order.status != "ON_HOLD"
    assert scene.saved["active"] is (way.to != "COMPLETED")


def test_factory_hold_of_an_old_order_is_asked_too(scene: Scene) -> None:
    """이 기능이 나오기 전에 공장이 태블릿에서 걸어 둔 보류도 본다."""
    way = BY_NAME["제작 완료"]
    make(scene, way)
    with editing(scene.order) as doc:
        doc["production"]["hold"] = {"active": True, "reason": "자재 대기", "at": "2026-12-01T09:00:00"}
    db_session.commit()
    body = go(scene, way).get_json()
    assert (body["code"], body["data"]["hold"]["reason"]) == ("HOLD_CONFIRM", "자재 대기")
    assert go(scene, way, hold_choice="release").status_code == 200
    assert scene.sd["production"]["hold"]["active"] is False


def test_old_hold_without_a_reason_is_not_lost(scene: Scene) -> None:
    """상태 글만 '보류'인 옛 주문을 보류한 채 넘겨도 보류가 사라지지 않는다."""
    make(scene, BY_NAME["상태 바꾸기"])
    scene.order.status = "ON_HOLD"
    db_session.commit()
    way = BY_NAME["상태 바꾸기"]
    assert go(scene, way).get_json()["data"]["hold"]["reason"] == ""
    assert go(scene, way, hold_choice="keep").status_code == 200
    assert (scene.order.erp_stage_code, scene.order.status, scene.saved["active"]) == ("MEASURE", "ON_HOLD", True)


def test_finishing_an_earlier_date_asks_only_when_the_whole_order_is_held(scene: Scene) -> None:
    """앞 날짜 완료는 단계를 옮기지 않는다. 주문을 통째로 보류했을 때만 묻고, 완료 표시를 지우는 것은 묻지 않는다."""
    make(scene, BY_NAME["날짜별 제작 완료(마지막 날)"])
    path = f"/api/orders/{scene.id}/production/date-done"
    ok(scene.hold(scope="items", items=[SHOE]))
    for done in (False, True):
        assert _post(scene, path, date=FIRST, done=done)[0] == 200
    ok(scene.free())
    ok(scene.hold())
    assert _post(scene, path, date=FIRST, done=False)[0] == 200
    status, body = _post(scene, path, date=FIRST, done=True)
    assert (status, body["code"]) == (409, "HOLD_CONFIRM")
    status, body = _post(scene, path, date=FIRST, done=True, hold_choice="keep")
    assert (status, body["data"]["final"], scene.saved["active"]) == (200, False, True)


def test_receiving_as_and_throwing_away_are_not_asked(scene: Scene) -> None:
    make(scene, BY_NAME["상태 바꾸기"]._replace(stage="COMPLETED"))
    scene.hold()
    answer = scene.client.post(f"/api/orders/{scene.id}/as/register", json={"as_content": "문짝 처짐"})
    assert answer.status_code == 200, answer.get_data(as_text=True)
    held = make(scene, BY_NAME["상태 바꾸기"])
    scene.hold()
    _list_page(scene, "delete", held)
    assert scene.order.status == "DELETED"


def test_undoing_a_finish_is_not_asked(scene: Scene) -> None:
    way = BY_NAME["제작 완료"]
    make(scene, way)
    scene.hold()
    go(scene, way, hold_choice="keep")
    sign_in(scene, scene.staff)
    answer = scene.client.post(f"/api/orders/{scene.id}/production/uncomplete", json={})
    assert answer.status_code == 200, answer.get_json()
    assert (scene.order.erp_stage_code, scene.order.status, scene.saved["active"]) == ("PRODUCTION", "ON_HOLD", True)


def test_same_button_can_be_sent_again_with_the_choice(scene: Scene) -> None:
    """물음에 걸린 요청은 저장되지 않으므로, 같은 번호표로 다시 보내도 넘어간다."""
    way = BY_NAME["CS 완료"]
    make(scene, way)
    scene.hold()
    headers = {"Idempotency-Key": "same-key"}
    path = way.path.format(id=scene.id)
    assert scene.client.post(path, json={}, headers=headers).status_code == 409
    assert scene.client.post(path, json={"hold_choice": "keep"}, headers=headers).status_code == 200
    assert scene.order.status == "COMPLETED"
