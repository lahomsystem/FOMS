"""AS 기사 휴대폰 화면에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. AS 기사 화면의 옛 코드를 지울 때 함께 지운다."""
from __future__ import annotations

from tools.qa.area_profiles import FIRST, NEW_YEAR, ApiRun, AreaProfile, BehaveRun, Get, ScreenRun, Shot
from tools.qa.page_steps import click
from tools.qa.real_orders import Row, json_at, plan, turn

READ, WRITE = "as_installer_read.txt", "as_installer_write.txt"
OPEN = click("[data-asi-open]")
REGION = click('[data-asi-view="region"]')


def _visits(get: Get) -> list[Row]:
    """기사 일정판에 있는 주문. 기사 화면은 AS 가 잡힌 주문만 연다."""
    return [{"visit": row["order_id"]} for row in turn(json_at(get, "/api/as/installer-board", "data", "rows"), 20)]


PROFILE = AreaProfile(
    page="/erp/as",
    root=".erp-as-installer",
    fixture="construction",
    tests="as_installer.txt",
    new_mark=None,  # 관리자로 열면 다른 화면으로 넘어간다. 볼 때는 `--as as_installer` 를 적는다
    away="/erp/construction/dashboard",
    api=(
        ApiRun("read", READ, NEW_YEAR),
        ApiRun("read-pg", READ, NEW_YEAR, pg=True),
        ApiRun("read-phone", READ, phone=True),
        ApiRun("write", WRITE),
        ApiRun("write-pg", WRITE, pg=True)),
    screens=(ScreenRun("hand", "as_installer_screens.txt", ("phone",)),),
    behave=(
        BehaveRun("look", "as_installer", ("phone_list", "phone_detail", "phone_shell")),
        BehaveRun("save", "as_installer", ("phone_resolved", "phone_unresolved", "phone_no_text", "phone_photo_refused"))),
    phone_shots=(
        FIRST,
        Shot("region", "지역", (REGION,), optional=True),
        Shot("detail", "상세", (OPEN,), optional=True)),
    phone_presses=(REGION, click('[data-asi-view="date"]'), OPEN, click("[data-asi-close]")),
    stage_addresses=plan(
        "/api/as/installer-board?view=date", "/api/as/installer-board?state=open",
        "/api/as/installer-board?view=region&state=done", "/api/as/installer-board?week={today}",
        "/api/as/installer-board?week={week_ago}&state=done", "/api/as/installer-board?date={tomorrow}",
        "/erp/as", "/api/as/installer-board", "/erp/api/notifications", "/erp/as/installer-detail/{visit}", "/api/orders/{visit}/structured",
        most=40, more=_visits))
