"""공장 화면의 보류. 켜면 막지 않고 알려만 주고, 끄면 예전처럼 막는다."""

from __future__ import annotations

import re
from typing import Any

import pytest

from db import db_session
from foms.core.order_doc import editing
from foms.services.order_hold.scope import held_uids
from models import ProductionRun
from tests.areas.order_hold.moves import SHEETS, TWO_SHEETS
from tests.areas.order_hold.scene import ITEMS, SHOE, Scene, day, ok
from tests.support.production_factory_seed import TABLET, set_cookies
from tests.support.production_open_home import cohort  # noqa: F401 — 태블릿 화면을 켜는 준비물
from tests.support.production_part_claim_seed import HOME, ONE, Person, login, make_user

#: 시공일. 당일 주문은 날짜 목록에 나오지 않을 때가 있어 이틀 뒤로 둔다.
WHEN = day(2)
LOOSE = {**TWO_SHEETS, "drawing_current_files": [{key: value for key, value in sheet.items() if key != "item_uids"}
                                                 for sheet in TWO_SHEETS["drawing_current_files"]]}
WORK = (("cut", "take"), ("cut", "done"), ("assemble", "take"), ("assemble", "done"), ("inspect", "take"), ("inspect", "done"))


pytestmark = pytest.mark.usefixtures("cohort")


@pytest.fixture
def lead(scene: Scene) -> Person:
    return make_user("가짜반장", lead=True)


def started(scene: Scene, sd: dict[str, Any] = TWO_SHEETS) -> None:
    """제작을 시작한 주문을 만든다."""
    scene.make(date=WHEN, **sd)
    db_session.add(ProductionRun(order_id=scene.id, status="IN_PROGRESS", steps=[], defects=[], is_current=True))
    db_session.commit()


def hold_shoe(scene: Scene, sd: dict[str, Any] = TWO_SHEETS) -> None:
    """제작 중인 주문에서 신발장만 보류한다."""
    started(scene, sd)
    ok(scene.hold(items=[SHOE]))


def page(scene: Scene, who: Person, url: str) -> str:
    login(scene.client, who)
    set_cookies(scene.client, TABLET)
    answer = scene.client.get(url)
    assert answer.status_code == 200, url
    return answer.get_data(as_text=True)


def press(scene: Scene, sheet: str, part: str, action: str) -> Any:
    seen = {"take": "none", "done": "need"}[action]
    return scene.client.post(ONE, json={"order_id": scene.id, "drawing_key": sheet, "part": part, "action": action, "seen": seen})


def screens(scene: Scene) -> list[str]:
    return [f"{HOME}?tab=date&day={WHEN}", f"{HOME}?tab=parts&part=cut&day={WHEN}", f"{HOME}?tab=steps", f"{HOME}?tab=all",
            f"/erp/production/sheet/{scene.id}"]


def test_the_rest_is_made_to_the_end_without_a_question(scene: Scene, lead: Person, code: str) -> None:
    """신발장만 보류하면 붙박이장은 재단부터 검수까지 창 없이 한다."""
    hold_shoe(scene)
    login(scene.client, lead)
    for part, action in WORK:
        answer = press(scene, SHEETS[0], part, action)
        assert answer.status_code == 200, (part, action, answer.get_json())
    assert scene.saved["active"] and held_uids(scene.sd) == [SHOE]


def test_a_wholly_held_order_can_still_be_worked_on(scene: Scene, lead: Person, code: str) -> None:
    scene.make(date=WHEN, **TWO_SHEETS)
    ok(scene.hold())
    login(scene.client, lead)
    assert press(scene, SHEETS[0], "cut", "take").status_code == 200


def test_switch_off_still_stops_the_factory(scene: Scene, lead: Person, code: str, monkeypatch: pytest.MonkeyPatch) -> None:
    scene.make(date=WHEN, **TWO_SHEETS)
    ok(scene.hold())
    monkeypatch.delenv("FOMS_ORDER_HOLD")
    login(scene.client, lead)
    assert press(scene, SHEETS[0], "cut", "take").status_code == 409
    for url in screens(scene):
        html = page(scene, lead, url)
        assert "foms-hold-tag" not in html and "hd-work" not in html and "data-hold-do" not in html, url


def test_every_factory_screen_tells_the_hold(scene: Scene, lead: Person, code: str) -> None:
    started(scene)
    ok(scene.hold())
    for url in screens(scene):
        html = page(scene, lead, url)
        assert "foms-hold-tag" in html and "자재가 안 들어옴" in html, url


def test_only_the_stopped_item_is_marked(scene: Scene, lead: Person, code: str) -> None:
    hold_shoe(scene)
    html = page(scene, lead, f"/erp/production/sheet/{scene.id}")
    assert html.count('<b class="foms-hold-tag"') == 1, "멈춘 제품의 도면 한 장에만 붙는다"
    assert "신발장 보류 중" in html
    cards = re.split(r'(?=<article)', page(scene, lead, f"{HOME}?tab=parts&part=cut&day={WHEN}"))
    of = {key: next(card for card in cards if f'data-key="{key}"' in card) for key in SHEETS}
    assert "foms-hold-tag" not in of[SHEETS[0]] and ">보류</span>" in of[SHEETS[1]]


def test_a_drawing_of_unknown_item_is_not_guessed(scene: Scene, lead: Person, code: str) -> None:
    hold_shoe(scene, LOOSE)
    html = page(scene, lead, f"/erp/production/sheet/{scene.id}")
    assert '<b class="foms-hold-tag"' not in html and "신발장 보류 중" in html


@pytest.mark.parametrize(("name", "extra", "allowed"), [
    ("반장", {"lead": True}, True), ("관리자", {"role": "ADMIN", "team": None}, True), ("재단 직원", {"part": "cut"}, False),
    ("영업", {"team": "SALES"}, True), ("시공팀", {"team": "CONSTRUCTION"}, False)])
def test_who_may_hold_at_the_factory(scene: Scene, code: str, app: Any, monkeypatch: pytest.MonkeyPatch, name: str,
                                     extra: dict[str, Any], allowed: bool) -> None:
    """시험에서는 꺼져 있는 앱 전체의 권한 검사까지 켜고 본다."""
    monkeypatch.setitem(app.config, "AUTH_POLICY_ENABLED", True)
    scene.make(date=WHEN, **TWO_SHEETS)
    who = make_user(name, **extra)
    if extra.get("team", "PRODUCTION") in ("PRODUCTION", None):
        assert ('data-hold-do="hold"' in page(scene, who, f"/erp/production/sheet/{scene.id}")) is allowed
    scene.who = who.id
    assert scene.hold().status_code == (200 if allowed else 403)
    assert scene.free().status_code == (200 if allowed else 403)


def test_the_lead_cannot_move_the_construction_date(scene: Scene, lead: Person) -> None:
    scene.make(date=day(3), **TWO_SHEETS)
    scene.who = lead.id
    assert scene.hold(construction="clear").status_code == 400
    ok(scene.hold())
    assert scene.free(construction_date=day(9)).status_code == 400
    ok(scene.free())
    assert scene.order.erp_construction_date == day(3)


def test_the_old_button_address_follows_the_new_rule(scene: Scene, lead: Person, code: str) -> None:
    """스위치를 켜기 전에 열어 둔 화면이 누르는 주소다."""
    scene.make(date=WHEN, **TWO_SHEETS)
    login(scene.client, lead)
    url = f"/api/orders/{scene.id}/production/hold"
    assert scene.client.post(url, json={"active": True, "reason": ""}).status_code == 400
    assert scene.client.post(url, json={"active": True, "reason": "자재 대기"}).status_code == 200
    assert scene.saved["reason"] == "자재 대기" and scene.saved["owner"]["id"] == "PRODUCTION"
    assert scene.client.post(url, json={"active": False}).status_code == 200
    assert not (scene.sd["workflow"].get("hold") or {}).get("active")


def test_cancelling_the_start_keeps_the_hold(scene: Scene, lead: Person, code: str) -> None:
    started(scene)
    ok(scene.hold())
    login(scene.client, lead)
    answer = scene.client.post(f"/api/orders/{scene.id}/production/cancel", json={"reason": "잘못 누름"})
    assert answer.status_code == 200, answer.get_json()
    assert scene.saved["active"]


def test_open_screens_hear_about_the_hold(scene: Scene, lead: Person, code: str) -> None:
    hold_shoe(scene)
    login(scene.client, lead)
    since = re.search(r'data-pp-since="([^"]+)"', page(scene, lead, f"{HOME}?tab=parts&part=cut&day={WHEN}"))
    assert since
    answer = scene.client.get(ONE, query_string={"order_ids": scene.id, "since": since.group(1)})
    assert answer.status_code == 200, answer.get_json()
    assert "신발장 보류 중" in str(answer.get_json()["data"]["blocks"])


def test_an_old_badge_without_a_record_can_be_released(scene: Scene, lead: Person, code: str) -> None:
    scene.make(date=WHEN, **TWO_SHEETS, production={"hold": {"active": True, "reason": "자재 대기"}})
    assert "자재 대기" in page(scene, lead, f"/erp/production/sheet/{scene.id}")
    scene.who = lead.id
    ok(scene.free())
    assert not scene.sd["production"]["hold"]["active"]


def test_names_with_markup_are_escaped(scene: Scene, lead: Person, code: str) -> None:
    scene.make(date=WHEN, **TWO_SHEETS)
    with editing(scene.order) as doc:
        doc["items"][1]["product_name"] = "<i>신발장</i>"
    db_session.commit()
    ok(scene.hold(items=[ITEMS[1]["uid"]], reason="<b>자재</b>"))
    for url in screens(scene):
        html = page(scene, lead, url)
        assert "<b>자재</b>" not in html and "<i>신발장</i>" not in html, url
