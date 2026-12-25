"""협력사 화면 구역에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 옛 코드를 지울 때 함께 지운다."""
from __future__ import annotations

import re

from tools.qa.area_profiles import FIRST, NEW_YEAR, ApiRun, AreaProfile, BehaveRun, Get, ScreenRun, Shot
from tools.qa.before_after import Client, Visit
from tools.qa.page_steps import Step, click, go, narrow

PAGE = "/partner"
ORDERS = f"{PAGE}?view=orders"
FIRST_ROW = click("[data-pp-row-href] td:nth-child(5)")
SHOTS = (
    FIRST,
    Shot("orders", "주문 목록", (go(ORDERS),)),
    Shot("shipments", "출고", (go(f"{PAGE}/shipments"),)),
    Shot("statements", "거래명세서", (go(f"{PAGE}/statements"),)),
    Shot("new", "새 주문", (go(f"{PAGE}/orders/new"),)))
PC_SHOTS = (*SHOTS, Shot("order", "주문 한 장", (go(ORDERS), FIRST_ROW), optional=True))
PRESSES = (go(ORDERS), narrow(-240), narrow(240), go(f"{PAGE}/shipments"), narrow(-240), narrow(240))


def stage_enter(viewer: Client) -> None:
    """협력사 관리 화면에 있는 첫 협력사 계정으로 대신 들어간다. 쓸 수 있는 계정이 없으면 LookupError."""
    listed = viewer.send(Visit("", "/admin/partners"))[2]
    for number in dict.fromkeys(re.findall(r"/admin/partners/users/(\d+)/", listed)):
        viewer.send(Visit("", f"/switch-user/{number}", "POST", form={}))
        if viewer.send(Visit("", PAGE))[0] == 200:
            return
    raise LookupError("스테이징에 쓸 수 있는 협력사 계정이 없습니다")


def _numbers(get: Get, address: str, kind: str, most: int) -> list[str]:
    """화면의 고리에 든 번호를 겹치지 않게 앞에서부터."""
    found = re.findall(rf'{PAGE}/{kind}/(\d+)', get(address)[1])
    return list(dict.fromkeys(found))[:most]


def stage_addresses(get: Get) -> list[str]:
    """메뉴의 화면과 주문 몇 장, 명세서 몇 장."""
    out = [PAGE, ORDERS, f"{PAGE}/shipments", f"{PAGE}/statements", f"{PAGE}/notices", f"{PAGE}/orders/new"]
    out += [f"{PAGE}/orders/{number}" for number in _numbers(get, ORDERS, "orders", 6)]
    return out + [f"{PAGE}/statements/{number}" for number in _numbers(get, f"{PAGE}/statements", "statements", 3)]


def stage_steps(get: Get, _size: str) -> list[Step]:
    """주문 셋과 출고 · 명세서를 연다. 저장 · 보내기 · 승인은 누르지 않는다."""
    orders = [go(f"{PAGE}/orders/{number}") for number in _numbers(get, ORDERS, "orders", 3)]
    return [go(ORDERS), *orders, go(f"{PAGE}/shipments"), go(f"{PAGE}/statements"), go(PAGE)]


PROFILE = AreaProfile(
    page=PAGE,
    root=".pp-main, .pp-notice, body.psf",
    new_mark="dist/partner-portal",  # 화면마다 묶음을 나눠도(partner-portal-home.js 따위) 머리는 같다
    fixture="partner_work",
    tests="partner_portal.txt",
    api=(
        ApiRun("read", "partner_portal_read.txt"),
        ApiRun("read-pg", "partner_portal_read.txt", NEW_YEAR, pg=True),
        ApiRun("write", "partner_portal_write.txt"),
        ApiRun("write-pg", "partner_portal_write.txt", NEW_YEAR, pg=True)),
    screens=(
        ScreenRun("main", "partner_portal_screens.txt"),
        ScreenRun("calendar", "partner_portal_screens_phone.txt", sizes=("phone",))),
    behave=(
        BehaveRun("home", "partner_portal", (
            "filters", "approve", "contact", "calendar", "shipments", "statements", "notices", "notice_window")),
        BehaveRun("new", "partner_portal_new", ("fields", "address", "items", "products", "options", "photos", "saves")),
        BehaveRun("order", "partner_portal_order", ("tabs", "from_list", "info", "push", "drawing", "files")),
        BehaveRun("work", "partner_portal_order", ("items", "delete", "intake", "intake_again"))),
    shots=PC_SHOTS,
    phone_shots=SHOTS,
    presses=PRESSES,
    phone_presses=PRESSES,
    stage_addresses=stage_addresses,
    stage_steps=stage_steps,
    stage_enter=stage_enter)
