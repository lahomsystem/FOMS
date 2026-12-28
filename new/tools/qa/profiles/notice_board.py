"""공지에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 공지의 옛 코드를 지울 때 함께 지운다."""
from __future__ import annotations

import re

from tools.qa.area_profiles import FIRST, NEW_YEAR, ApiRun, AreaProfile, BehaveRun, Get, ScreenRun, Shot
from tools.qa.page_steps import Step, click, go, narrow

PAGE = "/notices"
ADMIN = "/admin/notices"
OPEN = click(".foms-notice-item__head")
UNREAD = click(".foms-notice-filter__btn", 1)
SIZES = ("pc", "tablet", "phone")


def stage_addresses(get: Get) -> list[str]:
    """내 공지와 목록, 관리자 목록 · 새 공지, 그리고 앞에 나오는 공지 다섯의 수정 · 현황 화면."""
    ids = list(dict.fromkeys(re.findall(r'"id":\s*(\d+)', get("/api/admin/notices")[1])))[:5]
    return ["/api/notices", PAGE, "/api/admin/notices", "/api/admin/notices/audience-options", ADMIN, f"{ADMIN}/new",
            *(f"{ADMIN}/{number}/{page}" for number in ids for page in ("edit", "status"))]


def stage_steps(get: Get, size: str) -> list[Step]:
    """새 공지 화면에서 받을 사람과 미리 보기만 바꿔 본다. 저장하지 않는다. 목록의 글은 펴면 읽음으로 적히므로 누르지 않는다."""
    return [UNREAD, go(f"{ADMIN}/new"), click('[data-audience-chip="staff-all"]'), click('[data-audience-chip="partner-all"]')]


PROFILE = AreaProfile(
    page=PAGE,
    root=".foms-notice-page, .foms-notice-admin",
    windows=".modal.show, dialog[open], [data-foms-notice-popup], [data-foms-notice-gallery]",
    fixture="alerts",
    tests="notice_board.txt",
    new_mark="dist/notice-board",
    api=(
        ApiRun("read", "notice_board_read.txt", NEW_YEAR),
        ApiRun("read-pg", "notice_board_read.txt", NEW_YEAR, pg=True),
        ApiRun("read-phone", "notice_board_read.txt", NEW_YEAR, phone=True),
        ApiRun("write", "notice_board_write.txt"),
        ApiRun("write-pg", "notice_board_write.txt", pg=True)),
    screens=(ScreenRun("main", "notice_board_screens.txt", without=(".spinner-border",)),),
    # 확인하거나 읽으면 다음 장면에 안 뜨므로 하나씩 새 자료로 시작한다. 크기마다 사람이 달라 이름은 * 로 적는다.
    behave=(
        *(BehaveRun(f"{act.replace('_', '-')}-{size}", "notice_board", (f"*-{size}-{act}",))
          for size in SIZES for act in ("popup_gone", "popup")),
        *(BehaveRun(f"listing-{size}", "notice_board", (f"*-{size}-listing",)) for size in ("pc", "phone")),
        *(BehaveRun(f"{act.replace('_', '-')}-{size}", "notice_board", (f"admin-{size}-{act}",))
          for size in ("pc", "phone") for act in ("admin_status", "admin_write", "admin_edit", "admin_list"))),
    shots=(
        FIRST,
        Shot("open", "공지 하나를 폄", (OPEN,), optional=True),
        Shot("admin", "관리자 공지 목록", (go(ADMIN),)),
        Shot("new", "새 공지", (go(f"{ADMIN}/new"),)),
        Shot("status", "확인 현황", (go(f"{ADMIN}/1/status"),))),
    phone_shots=(FIRST, Shot("open", "공지 하나를 폄", (OPEN,), optional=True), Shot("new", "새 공지", (go(f"{ADMIN}/new"),))),
    presses=(OPEN, UNREAD, narrow(-240), narrow(240)),
    phone_presses=(OPEN, UNREAD),
    stage_addresses=stage_addresses,
    stage_steps=stage_steps)
