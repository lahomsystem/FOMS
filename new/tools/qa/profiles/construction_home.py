"""시공 화면(PC · 태블릿 · 휴대폰)에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 시공 화면의 옛 코드를 지울 때 함께 지운다."""
from __future__ import annotations

from tools.qa.area_profiles import FIRST, NEW_YEAR, ApiRun, AreaProfile, BehaveRun, ScreenRun, Shot
from tools.qa.page_steps import click, go, narrow

PAGE = "/erp/construction/dashboard"
READ = "construction_home_read.txt"
EXPAND = click('[data-bs-toggle="collapse"]')
#: 여는 단추가 없어 한 번도 보이지 않던 옛 알림 칸. 새 화면에는 없다.
GONE = ("#notification-panel",)
WEEK_DAY = click('.fld-week__day[data-date="2026-12-17"]')

PROFILE = AreaProfile(
    page=PAGE,
    root=".erp-construction-dashboard",
    windows=".foms-cgate-sheet, .modal.show, dialog[open]",
    fixture="construction",
    tests="construction_home.txt",
    away="/erp/completion",
    api=(
        ApiRun("read", READ),
        ApiRun("read-pg", READ, pg=True),
        ApiRun("read-phone", READ, phone=True),
        ApiRun("read-new-year", READ, NEW_YEAR)),
    screens=(
        ScreenRun("desk", "construction_home_screens_pc.txt", ("pc",), without=GONE),
        ScreenRun("table", "construction_home_screens_tablet.txt", ("tablet",), without=GONE),
        ScreenRun("hand", "construction_home_screens_phone.txt", ("phone",), without=GONE)),
    behave=(
        BehaveRun("pc", "construction_home", ("pc_*",)),
        BehaveRun("tablet", "construction_home", ("tablet_*",)),
        BehaveRun("phone", "construction_home", ("phone_*",))),
    shots=(FIRST, Shot("row", "줄을 펼침", (EXPAND,), optional=True), Shot("site", "집 하나", (go(f"{PAGE}?focus_order=78"),))),
    phone_shots=(FIRST, Shot("day", "내일", (WEEK_DAY,), optional=True), Shot("site", "집 하나", (go(f"{PAGE}?focus_order=78"),))),
    presses=(EXPAND, narrow(-240), narrow(240)),
    phone_presses=(WEEK_DAY,))
