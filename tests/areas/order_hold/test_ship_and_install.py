"""출고와 시공 화면의 보류 표와 까닭."""

from __future__ import annotations

import pytest

from db import db_session
from foms.areas.construction_home.queries.orders import compute_construction_kpis_and_badges as new_count
from foms.services.construction_read_model import compute_construction_kpis_and_badges as old_count
from foms.services.order_hold.work import hold_of
from models import Order, OrderScheduleDate
from tests.areas.order_hold.scene import SHOE, Scene, day, ok
from tests.support.production_factory_seed import PC, TABLET, set_cookies
from tests.support.production_open_home import PHONE, cohort  # noqa: F401 — 휴대폰과 태블릿 화면을 켜는 준비물
from tests.support.production_part_claim_seed import login, make_user

DEVICES = {"PC": PC, "태블릿": TABLET, "휴대폰": PHONE}
SHIP, INSTALL = "/erp/shipment?date={day}", "/erp/construction/dashboard?date={day}"
FIELD = "/erp/construction/dashboard?date={day}&focus_order={id}&tab=info"
SHEET = "/erp/shipment/tablet-sheet/{id}"
SCREENS = [(name, url) for name in DEVICES for url in (SHIP, INSTALL)] + [("휴대폰", FIELD), ("태블릿", SHEET)]

pytestmark = pytest.mark.usefixtures("cohort")


def page(scene: Scene, device: str, url: str) -> str:
    login(scene.client, make_user("가짜관리자", role="ADMIN", team=None))
    set_cookies(scene.client, DEVICES[device])
    answer = scene.client.get(url.format(day=day(0), id=scene.id))
    assert answer.status_code == 200
    return answer.get_data(as_text=True)


@pytest.mark.parametrize(("device", "url"), SCREENS)
def test_a_held_order_is_marked_and_stays_on_the_list(scene: Scene, code: str, device: str, url: str) -> None:
    scene.make("CONSTRUCTION", date=day(0))
    assert "foms-hold-tag" not in page(scene, device, url)
    ok(scene.hold())
    html = page(scene, device, url)
    assert "foms-hold-tag" in html and "자재가 안 들어옴" in html


@pytest.mark.parametrize(("device", "url"), SCREENS)
def test_a_held_item_is_named(scene: Scene, code: str, device: str, url: str) -> None:
    scene.make("CONSTRUCTION", date=day(0))
    ok(scene.hold(items=[SHOE]))
    assert "신발장 보류 중" in page(scene, device, url)


@pytest.mark.parametrize(("device", "url"), [("PC", SHIP), ("태블릿", SHEET), ("PC", INSTALL)])
def test_the_tag_sits_on_the_held_item_only(scene: Scene, code: str, device: str, url: str) -> None:
    scene.make("CONSTRUCTION", date=day(0))
    ok(scene.hold(items=[SHOE]))
    html = page(scene, device, url)
    assert html.count('<span class="foms-hold-tag">보류</span>') == 1
    assert html.split('<span class="foms-hold-tag">보류</span>')[1].split("신발장")[0].count("<") <= 2, "신발장 바로 앞에 붙는다"


@pytest.mark.parametrize(("device", "url"), SCREENS)
def test_switch_off_shows_nothing(scene: Scene, code: str, device: str, url: str, monkeypatch: pytest.MonkeyPatch) -> None:
    scene.make("CONSTRUCTION", date=day(0))
    ok(scene.hold())
    monkeypatch.delenv("FOMS_ORDER_HOLD")
    html = page(scene, device, url)
    assert "hd-work" not in html and "foms-hold-tag" not in html
    assert hold_of(scene.order) is None


def test_a_held_order_is_not_called_late(scene: Scene, code: str) -> None:
    """시공 화면의 '시공 임박' 숫자는 전체를 보류한 주문을 세지 않는다. 일부만 보류했으면 센다."""
    count = new_count if code == "새 코드" else old_count

    def near() -> int:
        return count(db_session.query(Order).filter_by(id=scene.id))[1]["construction_d3_count"]

    scene.make("CONSTRUCTION", date=day(1))
    assert near() == 1
    ok(scene.hold(items=[SHOE]))
    assert near() == 1
    ok(scene.free())
    ok(scene.hold())
    assert near() == 0


@pytest.mark.parametrize("device", ["PC", "태블릿", "휴대폰"])
def test_a_held_as_visit_stays_on_the_shipping_list(scene: Scene, code: str, device: str) -> None:
    """출고 화면의 AS 줄은 주문 상태 글이 AS 인 것만 고른다. 전체를 보류해도 방문할 줄이 사라지면 안 된다."""
    past = {"construction": {"date": day(-30), "time": "오전"}, "as_visit": {"date": day(0)}}
    scene.make("COMPLETED", status="AS_RECEIVED", date=day(-30))
    scene.order.structured_data = {**scene.sd, "schedule": past}
    db_session.add(OrderScheduleDate(order_id=scene.id, kind="as_visit", date=day(0), source="test"))
    db_session.commit()
    link = f'data-{"ship-ph-row" if device == "휴대폰" else "order-id"}="{scene.id}"'
    assert link in page(scene, device, SHIP)
    ok(scene.hold())
    html = page(scene, device, SHIP)
    assert link in html and "foms-hold-tag" in html
