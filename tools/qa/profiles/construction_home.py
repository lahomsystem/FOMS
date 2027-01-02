"""시공 화면(PC · 태블릿 · 휴대폰)에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 시공 화면의 옛 코드를 지울 때 함께 지운다."""
from __future__ import annotations

from tools.qa.area_profiles import FIRST, NEW_YEAR, ApiRun, AreaProfile, BehaveRun, ScreenRun, Shot
from tools.qa.page_steps import click, go, narrow
from tools.qa.real_orders import plan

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
    phone_presses=(WEEK_DAY,),
    # 위 알림 칸에 들어 있던 글. 옛 화면에서도 눈에 보인 적이 없다.
    without_text=(r"알림", r"모두 읽음", r"알림이 없습니다\."),
    stage_addresses=plan(
        "/erp/construction/dashboard?stage=시공대기&sort=construction_date&page=2",
        "/erp/construction/dashboard", "/erp/construction/dashboard?view=fragment", "/erp/construction/dashboard?view=list",
        "/erp/construction/dashboard?stage=시공대기", "/erp/construction/dashboard?stage=시공중",
        "/erp/construction/dashboard?stage=시공완료", "/erp/construction/dashboard?mine=1", "/erp/construction/dashboard?mine=0",
        "/erp/construction/dashboard?sort=measure_date", "/erp/construction/dashboard?sort=construction_date&dir=desc",
        "/erp/construction/dashboard?page=2", "/erp/construction/dashboard?page=abc", "/erp/construction/dashboard?undated=1",
        "/erp/construction/dashboard?partner=1", "/erp/construction/dashboard?partner=none",
        "/erp/construction/dashboard?partner_org=1", "/erp/construction/dashboard?urgent=1",
        "/erp/construction/dashboard?alert=1", "/erp/construction/dashboard?alert_type=construction_d3",
        "/erp/construction/dashboard?alert_type=measurement_d4", "/erp/construction/dashboard?alert_type=production_d2",
        "/erp/construction/dashboard?team=CONSTRUCTION", "/erp/construction/dashboard?team=CS",
        "/erp/construction/dashboard?q={name}", "/erp/construction/dashboard?q={tail}",
        "/erp/construction/dashboard?search={order}", "/erp/construction/dashboard?q={address}",
        "/erp/construction/dashboard?focus_order={order}", "/erp/construction/dashboard?focus_order={order}&view=fragment",
        "/erp/construction/dashboard?date={built}", "/erp/construction/dashboard?worker={worker}",
        "/erp/construction/dashboard?date={built}&worker={worker}", "/erp/construction/dashboard?undated=1&worker={worker}",
        most=45))
