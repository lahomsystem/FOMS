"""시공 체크리스트 — 도면팀이 저장하면 올라가고, 기사님이 확인하고, 시공 당일에 바뀌면 알린다.

도면 저장은 옛 코드와 새 코드가 같은 서버 코드를 부르므로 두 주소 함수로 모두 해 본다.
"""
from __future__ import annotations

import copy
from datetime import timedelta
from pathlib import Path
from typing import Any, Optional

import pytest

import foms.api.drawing.wizard as old_wizard
import foms.areas.drawing_wizard.routes.state as new_wizard
import foms.areas.construction_home.service.phone_home as new_phone
import foms.services.construction.phone_home as old_phone
from db import db_session
from foms.services.install_checklist.schemas import MAX_ROWS, NOTICE_TYPE, rows_error
from foms.services.install_checklist.views import phone_list
from foms.core.clock import get_today_kst
from models import Notification, Order, SecurityLog, User
from tests.support.session_login import login_user
from tests.support.users import create_user

CREW, OTHER = "가짜박성호", "가짜이도윤"
SIG, NEW_SIG = "v2:1a.abc", "v2:1b.abc"
VIEW = "erp_orders_drawing_wizard.api_put_drawing_wizard"


def _row(item_id: str, text: str, **more: Any) -> dict[str, Any]:
    return {"id": item_id, "text": text, **more}


def _sheet(sheet_id: str, rows: Optional[list[dict[str, Any]]] = None) -> dict[str, Any]:
    more = {} if rows is None else {"checklist": rows}
    return {"id": sheet_id, "name": sheet_id, "form": {}, "objects": [], **more}


def _entry(sheet_id: str, sig: str = SIG) -> dict[str, Any]:
    return {"key": f"orders/1/drawing/{sheet_id}.png", "filename": f"{sheet_id}.png", "sheet_id": sheet_id, "sig": sig}


def _person(name: str, team: str) -> int:
    return create_user(name, name, team=team, hash_password=False, returns="id")


@pytest.fixture(autouse=True)
def _on(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FOMS_INSTALL_CHECKLIST", "1")


@pytest.fixture(params=[old_wizard, new_wizard], ids=["옛 코드", "새 코드"])
def scene(request: Any, client: Any, monkeypatch: pytest.MonkeyPatch) -> Any:
    monkeypatch.setitem(client.application.view_functions, VIEW, request.param.api_put_drawing_wizard)
    return Scene(client)


class Scene:
    """오늘 시공하는 집 하나와 도면팀 · 시공 기사님."""

    def __init__(self, client: Any) -> None:
        self.client = client
        self.people = {name: _person(name, team) for name, team in (("도면", "DRAWING"), (CREW, "CONSTRUCTION"), (OTHER, "CONSTRUCTION"))}
        self.stamp: Optional[str] = None
        day = get_today_kst().isoformat()
        order = Order(received_date=day, customer_name="홍길동", phone="010-0000-0000", address="서울", product="붙박이장",
                      status="CONSTRUCTION", erp_stage_code="CONSTRUCTION", is_erp_order=True)
        order.structured_data = {
            "parties": {"customer": {"name": "홍길동"}}, "workflow": {"stage": "CONSTRUCTION"},
            "items": [{"product_name": "붙박이장"}], "shipment": {"construction_workers": [CREW]},
            "schedule": {"construction": {"date": day}}, "drawing_current_files": [_entry("s-1")]}
        db_session.add(order)
        db_session.commit()
        self.id = order.id

    @property
    def drafter(self) -> User:
        return db_session.get(User, self.people["도면"])

    @property
    def crew(self) -> User:
        return db_session.get(User, self.people[CREW])

    @property
    def order(self) -> Order:
        db_session.expire_all()
        return db_session.get(Order, self.id)

    @property
    def shown(self) -> dict[str, Any]:
        return (self.order.structured_data or {}).get("install_checklist") or {}

    def change(self, **more: Any) -> None:
        order = self.order
        order.structured_data = {**copy.deepcopy(order.structured_data), **more}
        db_session.commit()

    def save(self, *sheets: dict[str, Any], sig: str = SIG, auto: bool = False) -> Any:
        login_user(self.client, self.drafter)
        answer = self.client.put(f"/api/orders/{self.id}/drawing-wizard", json={
            "state": {"v": 1, "sheets": list(sheets)}, "auto": auto, "base_updated_at": self.stamp,
            "sheet_sigs": {sheet["id"]: sig for sheet in sheets}})
        body = answer.get_json()
        assert answer.status_code == 200, body
        self.stamp = body["data"]["updated_at"]
        return body

    def check(self, item_id: str, is_checked: Any = True, who: Optional[User] = None) -> Any:
        login_user(self.client, who or self.crew)
        return self.client.post(f"/api/orders/{self.id}/install-checklist/check",
                                json={"sheet_id": "s-1", "item_id": item_id, "checked": is_checked})

    def phone(self, who: Optional[User] = None) -> Any:
        return phone_list(self.order, who or self.crew, get_today_kst().isoformat())

    def notices(self) -> list[Notification]:
        return db_session.query(Notification).filter_by(order_id=self.id, notification_type=NOTICE_TYPE).all()


def test_only_a_pressed_save_reaches_the_crew(scene: Scene) -> None:
    """자동 저장은 도면에만 남고, [저장]을 눌러야 기사님께 보인다."""
    rows = [_row("i-1", "몰딩 확인", x=100, y=200), _row("i-2", "  ")]
    scene.save(_sheet("s-1", rows), auto=True)
    assert scene.shown == {} and scene.phone() is None
    assert scene.order.structured_data["drawing_wizard"]["sheets"][0]["checklist"] == rows
    scene.save(_sheet("s-1", rows))
    found = scene.phone()
    assert found["sheets"][0]["rows"] == [
        {"id": "i-1", "no": 1, "text": "몰딩 확인", "changed": False, "done": False, "x": 100, "y": 200}]
    assert (found["total"], found["done"]) == (1, 0)


def test_an_old_window_does_not_wipe_the_rows(scene: Scene) -> None:
    """체크리스트를 모르는 창이 저장하면 그대로 두고, 빈 목록을 보내면 지운다."""
    scene.save(_sheet("s-1", [_row("i-1", "몰딩 확인")]))
    scene.save(_sheet("s-1"))
    assert scene.phone()["total"] == 1
    scene.save(_sheet("s-1", []))
    assert scene.shown == {}


def test_place_shows_only_on_the_same_picture(scene: Scene) -> None:
    """도면을 고치고 다시 전달하지 않았으면 글만 보인다. 전달하지 않은 시트는 보이지 않는다."""
    rows = [_row("i-1", "몰딩 확인", x=100, y=200)]
    scene.save(_sheet("s-1", rows), _sheet("s-2", rows), sig=NEW_SIG)
    found = scene.phone()
    assert [sheet["id"] for sheet in found["sheets"]] == ["s-1"]
    assert "x" not in found["sheets"][0]["rows"][0]
    login_user(scene.client, scene.drafter)
    desk = scene.client.get(f"/api/orders/{scene.id}/install-checklist").get_json()["data"]
    assert (desk["s-1"]["place_hidden"], desk["s-2"]["place_hidden"]) == (True, False)
    scene.change(drawing_current_files=[_entry("s-1", NEW_SIG)])
    assert scene.phone()["sheets"][0]["rows"][0]["x"] == 100


def test_check_and_take_back(scene: Scene) -> None:
    """확인하면 누른 사람과 때가 남고, 두 번 눌려도 같고, 취소하면 지워진다."""
    scene.save(_sheet("s-1", [_row("i-1", "몰딩 확인")]))
    assert scene.check("i-1").status_code == 200 and scene.check("i-1").status_code == 200
    assert scene.shown["checks"]["s-1:i-1"]["by_name"] == CREW
    assert scene.phone()["done"] == 1
    login_user(scene.client, scene.drafter)
    desk = scene.client.get(f"/api/orders/{scene.id}/install-checklist").get_json()["data"]
    assert desk["s-1"]["done"]["i-1"]["by"] == CREW
    assert scene.check("i-1", False).status_code == 200
    assert scene.shown["checks"] == {}
    assert db_session.query(SecurityLog).filter(SecurityLog.message.contains("시공 체크리스트 확인")).count() >= 1


def test_rewritten_row_loses_its_check_and_says_changed(scene: Scene) -> None:
    """확인한 줄의 글을 고치면 확인이 풀리고 '바뀜'이 붙는다. 다시 확인하면 '바뀜'이 없어진다."""
    scene.save(_sheet("s-1", [_row("i-1", "몰딩 확인"), _row("i-2", "콘센트 확인")]))
    scene.check("i-1")
    scene.check("i-2")
    scene.save(_sheet("s-1", [_row("i-1", "몰딩 100 확인"), _row("i-2", "콘센트 확인", x=1, y=1)]))
    rows = scene.phone()["sheets"][0]["rows"]
    assert [(row["changed"], row["done"]) for row in rows] == [(True, False), (False, True)]
    scene.save(_sheet("s-1", [_row("i-1", "몰딩 100 확인")]))
    assert scene.phone()["sheets"][0]["rows"][0]["changed"]
    scene.check("i-1")
    assert not scene.phone()["sheets"][0]["rows"][0]["changed"]


def test_refusals(scene: Scene) -> None:
    """지운 줄과 시공을 마친 집은 409, 모양이 틀리면 400, 시공 일을 못 하는 사람은 막힌다."""
    scene.save(_sheet("s-1", [_row("i-1", "몰딩 확인")]))
    assert scene.check("i-9").status_code == 409
    assert scene.check("i-1", "네").status_code == 400
    outsider = _person("공장", "PRODUCTION")
    assert scene.check("i-1", who=db_session.get(User, outsider)).status_code == 403
    order = scene.order
    order.status = order.erp_stage_code = "COMPLETED"
    scene.change(workflow={"stage": "COMPLETED"})
    assert scene.check("i-1").status_code == 409
    assert scene.shown["checks"] == {}


def test_notice_goes_to_todays_crew_only(scene: Scene) -> None:
    """시공 당일에 글이 바뀌면 오늘 가는 기사님께 하나만 간다. 위치만 옮기거나 다른 날이면 가지 않는다."""
    scene.save(_sheet("s-1", [_row("i-1", "몰딩 확인")]), auto=True)
    assert scene.notices() == []
    scene.save(_sheet("s-1", [_row("i-1", "몰딩 확인"), _row("i-2", "콘센트 확인")]))
    sent = scene.notices()
    assert [(one.target_user_id, one.title) for one in sent] == [(scene.crew.id, "시공 체크리스트")]
    scene.save(_sheet("s-1", [_row("i-1", "몰딩 확인", x=5, y=5)]))
    scene.save(_sheet("s-1", [_row("i-1", "몰딩 확인")]), _sheet("s-2", [_row("i-1", "전달하지 않은 시트")]))
    assert len(scene.notices()) == 1
    later = (get_today_kst() + timedelta(days=1)).isoformat()
    scene.change(schedule={"construction": {"date": later}})
    scene.save(_sheet("s-1", [_row("i-1", "내일 볼 글")]))
    assert len(scene.notices()) == 1


def test_switch_off_leaves_no_trace(scene: Scene, monkeypatch: pytest.MonkeyPatch) -> None:
    """스위치를 끄면 도면 저장은 되고 기사님 자리로는 올라가지 않으며 주소도 닫힌다."""
    monkeypatch.delenv("FOMS_INSTALL_CHECKLIST")
    scene.save(_sheet("s-1", [_row("i-1", "몰딩 확인")]))
    assert scene.shown == {} and scene.notices() == []
    assert scene.check("i-1").status_code == 404


@pytest.mark.parametrize("module", [old_phone, new_phone], ids=["옛 코드", "새 코드"])
def test_phone_home_card_carries_the_list(app: Any, client: Any, module: Any) -> None:
    scene = Scene(client)
    scene.save(_sheet("s-1", [_row("i-1", "몰딩 확인")]))
    home = module.build_phone_home(db_session, user=scene.crew, mine_only=False)
    card = next(card for card in home["cards"] if card["id"] == scene.id)
    assert (card["checklist"]["total"], card["checklist"]["can"]) == (1, True)


@pytest.mark.parametrize(("rows", "is_ok"), [
    ([], True), ([_row("i-1", "글", x=0, y=1040)], True), ("글", False), ([_row("i 1", "글")], False),
    ([_row("i-1", "가" * 201)], False), ([_row("i-1", "글", x=-1, y=0)], False), ([_row("i-1", "글", x=True, y=0)], False),
    ([_row(f"i-{n}", "글") for n in range(MAX_ROWS + 1)], False)])
def test_shape(rows: Any, is_ok: bool) -> None:
    assert (rows_error({"checklist": rows}) is None) == is_ok


@pytest.mark.parametrize("page", ["construction/partials/dashboard_body.html", "construction_home/body.html"])
def test_phone_script_runs_once_per_tab(page: str) -> None:
    """이 표시가 빠지면 화면을 오갈 때마다 듣기가 쌓여, 한 번 누른 확인이 바로 취소된다."""
    text = (Path(__file__).resolve().parents[2] / "templates" / page).read_text(encoding="utf-8")
    tag, = [line for line in text.splitlines() if "dist/install-checklist-phone.js" in line]
    assert "<script data-foms-run-once " in tag
