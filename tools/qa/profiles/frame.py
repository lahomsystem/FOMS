"""공용 틀 구역에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 공용 틀의 옛 코드를 지울 때 함께 지운다.

틀은 제 주소가 없어 다른 구역의 화면으로 본다. 그 구역이 옛 코드든 새 코드든 양쪽이 같으면 된다.
"""
from __future__ import annotations

from tools.qa.area_profiles import FIRST, ApiRun, AreaProfile, BehaveRun, ScreenRun, Shot
from tools.qa.page_steps import click, key
from tools.qa.real_orders import plan

#: 날짜 고르기 창은 body 끝에 늦게 붙어, 바쁠 때는 찍힌 자리가 다르다.
LATE = (".flatpickr-calendar",)
#: 새 틀이 로그인한 사람을 스크립트에 건네는 숨은 자리. 옛 틀에는 없고 눈에 보이지 않는다.
HIDDEN = ("#frame-user",)

PROFILE = AreaProfile(
    page="/erp/dashboard",
    root="body:has(.erp-dashboard-orders)",  # 틀은 어디에나 있어, 화면을 떠났는지는 본문으로 가린다
    windows=".foms-tablet-sheet:not([hidden]), .offcanvas.show, .modal.show, dialog[open]",
    fixture="board",
    tests="frame.txt",
    new_mark="dist/frame-",
    away="/erp/history/",
    api=(ApiRun("pages", "frame_pages.txt"), ApiRun("pages-phone", "frame_pages.txt", phone=True)),
    screens=(
        ScreenRun("layouts", "frame_layouts.txt", without=LATE + HIDDEN),
        ScreenRun("desk", "frame_menu_pc.txt", ("pc", "tablet"), without=HIDDEN),
        ScreenRun("open", "frame_menu_open.txt", ("pc",), without=HIDDEN),
        ScreenRun("hand", "frame_menu_phone.txt", ("phone",), without=HIDDEN)),
    behave=(
        BehaveRun("menu", "frame", ("user_menu", "mine_only", "phone_menu")),
        BehaveRun("looks", "frame", ("text_size", "screen_size", "phone_text_size")),
        BehaveRun("shell", "frame", ("travel", "phone_travel", "refused"))),
    shots=(FIRST, Shot("user", "내 메뉴", (click("#userDropdown"),), optional=True)),  # 태블릿에는 이 단추가 없다
    phone_shots=(FIRST,),
    presses=(click("#userDropdown"), key("Escape")),
    phone_presses=(),
    stage_addresses=plan(
        "/admin", "/profile", "/erp/construction/dashboard", "/erp/completion", "/erp/drawing-workbench", "/erp/measurement",
        "/erp/dashboard", "/add", "/erp/production/home", "/erp/shipment", "/wdcalculator", "/edit/{order}",
        "/edit/{order}?embedded=1", most=21))
