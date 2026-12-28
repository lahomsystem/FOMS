"""회사 관리 구역에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 회사 관리의 옛 코드를 지울 때 함께 지운다."""
from __future__ import annotations

import re

from tools.qa.area_profiles import FIRST, NEW_YEAR, ApiRun, AreaProfile, BehaveRun, Get, ScreenRun, Shot
from tools.qa.page_steps import Step, click, narrow

PAGE = "/admin/users"
MENU = "[data-menu-item]:not(:disabled)"
NOTIFICATIONS = "[data-notif-toggle]"
#: 저장하는 장면 묶음. 한 묶음 안에서는 앞 장면이 저장한 것이 남는다.
SAVES = {"save": ("add_person", "edit_person", "refused_edit"), "list": ("approve", "reject", "delete", "reset_requests"),
         "tools": ("drafts", "team_menus")}
#: 새 관리자 홈에서 뺀 '메뉴 관리' 탭의 글.
MENU_TAB = ("메뉴 관리", "메뉴 구성 설정", "메뉴 항목을 추가하거나 제거하고 순서를 변경할 수 있습니다.*", r"메뉴 구성 \(JSON\)",
            r'\{ "main_menu": .*', "입력 형식 예시", "메뉴 설정 저장")
EDIT = click('.erp-userlist-cards a[href*="/admin/users/edit/"]')


def stage_addresses(get: Get) -> list[str]:
    """홈 · 초안 · 팀 메뉴와 목록 둘 · 추가 화면, 그리고 앞에 나오는 사람 열둘의 수정 화면."""
    people = re.findall(r'href="(/admin/users/edit/\d+)"', get(PAGE)[1])
    return ["/admin", "/admin/sent-unregistered-drafts", "/admin/team-menus", PAGE, f"{PAGE}?policy=legacy", f"{PAGE}/add", *list(dict.fromkeys(people))[:12]]


def stage_steps(get: Get, size: str) -> list[Step]:
    """한 사람의 수정 화면을 열어 메뉴와 알림 칸을 누른다. 저장하지 않는다."""
    return [EDIT, click(MENU), click(MENU, 1), click("[data-menu-reset]"), click(NOTIFICATIONS), click("[data-notif-all-on]")]


PROFILE = AreaProfile(
    page=PAGE,
    root=".container",
    windows=".modal.show, dialog[open]",
    fixture="company_admin",
    tests="company_admin.txt",
    away="/erp/dashboard",
    without_text=MENU_TAB,
    api=(
        ApiRun("read", "company_admin_read.txt", NEW_YEAR),
        ApiRun("read-pg", "company_admin_read.txt", NEW_YEAR, pg=True),
        ApiRun("read-phone", "company_admin_read.txt", NEW_YEAR, phone=True),
        ApiRun("write", "company_admin_write.txt"),
        ApiRun("write-pg", "company_admin_write.txt", pg=True)),
    screens=(ScreenRun("main", "company_admin_screens.txt", ("pc", "tablet", "phone")),
             # 새 관리자 홈에는 '메뉴 관리' 탭이 없다.
             ScreenRun("home", "company_admin_home.txt", ("pc", "tablet", "phone"), without=("#adminTabs", "#adminTabContent"))),
    # 저장하는 장면은 자료를 바꾸므로 크기마다 새 자료로 시작한다.
    behave=(
        BehaveRun("look", "company_admin", ("menu_choice", "notifications", "filters")),
        *(BehaveRun(f"{name}-{size}", "company_admin", tuple(f"admin-{size}-{act}" for act in acts))
          for size in ("pc", "phone") for name, acts in SAVES.items())),
    shots=(
        FIRST,
        Shot("edit", "수정 화면", (EDIT,)),
        Shot("menu", "메뉴 하나를 끔", (click(MENU),)),
        Shot("notifications", "알림 묶음을 폄", (click(NOTIFICATIONS),))),
    phone_shots=(FIRST, Shot("edit", "수정 화면", (EDIT,))),
    presses=(EDIT, click(MENU), click("[data-menu-reset]"), click(NOTIFICATIONS), click("[data-notif-all-on]"), narrow(-240), narrow(240)),
    phone_presses=(EDIT, click(MENU), click("[data-menu-reset]"), click(NOTIFICATIONS)),
    stage_addresses=stage_addresses,
    stage_steps=stage_steps)
