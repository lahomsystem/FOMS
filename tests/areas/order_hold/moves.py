"""단계를 넘기는 길과, 그 길마다 필요한 가짜 주문."""

from __future__ import annotations

import copy
from collections.abc import Callable
from typing import Any, NamedTuple, Optional

from db import db_session
from foms.core.order_doc import editing
from models import User
from tests.areas.order_hold.scene import ITEMS, SHOE, Scene, day
from tests.support.confirm_quest_sd import lee_daeun_sd
from tests.support.confirm_seed import DEFAULT_DRAWING_KEY, confirmed_drawing_sd
from tests.support.production_factory_seed import put_mark, set_factory_done
from tests.support.production_part_claim_seed import Person, Seed
from tests.support.production_steps_seed import inspected_steps
from tests.support.session_login import login_user

DRAWN = confirmed_drawing_sd()
SENT = {**DRAWN, "drawing_status": "TRANSFERRED", "drawing_transfer_history": DRAWN["drawing_transfer_history"][:1]}
INSPECTED = {"production": {"steps": inspected_steps()}}
APPROVED = {**DRAWN, "quests": lee_daeun_sd()["quests"]}
PROVED = {"construction": {"evidence": {"after": [1, 2], "signature_att_id": 3}}}
FIRST, LAST = day(2), day(3)
SHEETS = ("a.png", "b.png")
#: 도면 두 장. 제품도 하나씩 이어져 있다.
TWO_SHEETS = {
    "drawing_status": "CONFIRMED",
    "drawing_current_files": [{"key": key, "filename": key, "sheet_id": key, "item_uids": [item["uid"]]}
                              for key, item in zip(SHEETS, ITEMS)]}


class Way(NamedTuple):
    """길 하나. ``stage`` 의 주문에 ``body`` 를 보내면 ``to`` 로 넘어간다."""

    name: str
    stage: str
    path: str
    body: dict[str, Any]
    to: str
    sd: dict[str, Any] = {}
    ready: Optional[Callable[[Scene], None]] = None
    #: 스위치를 끄면 보류로 막는 길인지.
    blocks_when_off: bool = False
    #: 물음에 실리는 다음 단계. 대개 ``to`` 와 같다.
    asks_as: str = ""
    by_partner: bool = False


def _not_erp(scene: Scene) -> None:
    scene.order.is_erp_order = False
    db_session.commit()


def _with_as(scene: Scene) -> None:
    """AS 를 접수하고 방문까지 시작한다."""
    for step, body in (("register", {"as_content": "문짝 처짐"}), ("start", {"reason": "방문", "description": "문짝 조정"})):
        answer = scene.client.post(f"/api/orders/{scene.id}/as/{step}", json=body)
        assert answer.status_code == 200, answer.get_json()


def _mark_done(scene: Scene) -> None:
    person = Person(scene.staff, "staff", "ADMIN", "가짜직원")
    for number in range(len(SHEETS)):
        for part in ("cut", "assemble", "inspect"):
            put_mark(Seed(scene.id, SHEETS), number, part, "DONE", person)


def _one_date_left(scene: Scene) -> None:
    """앞 날짜 제품은 제작을 마쳤고 마지막 날짜만 남았다."""
    _mark_done(scene)
    with editing(scene.order) as doc:
        doc["items"][0]["construction_date"], doc["items"][1]["construction_date"] = FIRST, LAST
    db_session.commit()
    answer = scene.client.post(f"/api/orders/{scene.id}/production/date-done", json={"date": FIRST, "done": True})
    assert answer.status_code == 200, answer.get_json()


def _one_factory_left(scene: Scene) -> None:
    """2공장은 제작을 마쳤고 1공장만 남았다."""
    _mark_done(scene)
    with editing(scene.order) as doc:
        doc["drawing_factory"] = {"sheets": {SHEETS[1]: 2}, "files": {}, "at": "2026-11-24T00:00:00+00:00", "by_name": "가짜"}
    db_session.commit()
    set_factory_done(scene.id, 2, [SHEETS[1]])


def _key_of_ours(scene: Scene) -> None:
    """협력사는 이 주문의 이름으로 저장된 도면만 받는다."""
    with editing(scene.order) as doc:
        doc["drawing_current_files"][0]["key"] = f"orders/{scene.id}/drawing/v1.png"
    db_session.commit()


def _measured(scene: Scene) -> None:
    """협력사가 실측을 마치고 치수까지 넣었다."""
    with editing(scene.order) as doc:
        doc["partner_intake"] = {"measured_on": day(-1)}
        for item in doc["items"]:
            item["spec_rows"] = [{"spec_width": "1200"}]
    db_session.commit()


def _move(name: str, path: str, value_key: str, ready: Any = None, **more: Any) -> Way:
    return Way(name, "RECEIVED", path, {"order_id": "{id}", value_key: "MEASURE", **more}, "MEASURE", ready=ready)


ONE, FIELD = "/api/update_order_status", "/api/update_order_field"
WAYS = (
    _move("상태 바꾸기", ONE, "status"),
    _move("상태 바꾸기(엔진을 안 거침)", ONE, "status", _not_erp),
    _move("칸 고치기", FIELD, "value", field="status"),
    _move("칸 고치기(엔진을 안 거침)", FIELD, "value", _not_erp, field="status"),
    Way("단계 강제 변경", "DRAWING", "/api/orders/{id}/workflow/stage-override",
        {"to_stage": "PRODUCTION", "reason": "시험입니다", "confirm": True}, "PRODUCTION"),
    Way("할 일 승인", "MEASURE", "/api/orders/{id}/quest/approve", {"team": "SALES"}, "DRAWING"),
    Way("도면 받음", "DRAWING", "/api/orders/{id}/confirm-drawing-receipt", {}, "CONFIRM", SENT),
    Way("제작 시작", "CONFIRM", "/api/orders/{id}/production/start", {}, "PRODUCTION", APPROVED, blocks_when_off=True),
    Way("제작 시작(이미 생산 단계)", "PRODUCTION", "/api/orders/{id}/production/start", {}, "PRODUCTION", DRAWN, blocks_when_off=True),
    Way("제작 완료", "PRODUCTION", "/api/orders/{id}/production/complete", {}, "CONSTRUCTION", {**DRAWN, **INSPECTED},
        blocks_when_off=True),
    Way("날짜별 제작 완료(마지막 날)", "PRODUCTION", "/api/orders/{id}/production/date-done", {"date": LAST, "done": True},
        "CONSTRUCTION", TWO_SHEETS, _one_date_left, blocks_when_off=True),
    Way("공장별 제작 완료(마지막 공장)", "PRODUCTION", "/api/orders/{id}/production/factory-done", {"factory": 1, "done": True},
        "CONSTRUCTION", TWO_SHEETS, _one_factory_left, blocks_when_off=True),
    Way("수정 제작", "CONSTRUCTION", "/api/orders/{id}/production/rework", {"reason": "치수가 다름", "keys": [DEFAULT_DRAWING_KEY]},
        "PRODUCTION", {**DRAWN, **INSPECTED}, blocks_when_off=True),
    Way("시공 완료", "CONSTRUCTION", "/api/orders/{id}/construction/complete", {}, "COMPLETED", PROVED, blocks_when_off=True),
    Way("재시공 접수", "CONSTRUCTION", "/api/orders/{id}/remake", {"item_refs": [SHOE], "reason": "make", "note": "가짜 흠집"},
        "CONSTRUCTION", blocks_when_off=True),
    Way("CS 완료", "CS", "/api/orders/{id}/cs/complete", {}, "COMPLETED", blocks_when_off=True),
    Way("AS 완료", "COMPLETED", "/api/orders/{id}/as/complete", {}, "COMPLETED", ready=_with_as),
)
#: 협력사가 자기 화면에서 넘기는 길.
PARTNER_WAYS = (
    Way("도면 요청", "MEASURE", "/api/partner/orders/{id}/request-drawing", {}, "DRAWING", ready=_measured, by_partner=True),
    Way("보낸 도면 확인", "DRAWING", "/api/partner/orders/{id}/drawing-receipt", {}, "CONFIRM", SENT, _key_of_ours, by_partner=True),
    Way("이대로 만들어 주세요", "CONFIRM", "/api/partner/orders/{id}/approve-drawing", {}, "CONFIRM", DRAWN,
        asks_as="PRODUCTION", by_partner=True),
)


def sign_in(scene: Scene, user_id: int) -> None:
    login_user(scene.client, db_session.get(User, user_id))


def make(scene: Scene, way: Way, **more: Any) -> int:
    """길에 맞는 주문을 만든다. 시공일은 오늘이고, 직원은 관리자다."""
    db_session.get(User, scene.staff).role = "ADMIN"
    db_session.commit()
    scene.make(way.stage, date=day(0), org="가상가구" if way.by_partner else None, **{**copy.deepcopy(way.sd), **more})
    sign_in(scene, scene.staff)
    if way.ready:
        way.ready(scene)
    return scene.id


def go(scene: Scene, way: Way, **more: Any) -> Any:
    """길을 한 번 지나 본다."""
    sign_in(scene, scene.partner if way.by_partner else scene.staff)
    body = {key: scene.id if value == "{id}" else value for key, value in way.body.items()}
    return scene.client.post(way.path.format(id=scene.id), json={**body, **more})
