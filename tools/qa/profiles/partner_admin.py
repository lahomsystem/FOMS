"""협력사 관리 구역에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 옛 코드를 지울 때 함께 지운다."""
from __future__ import annotations

import re

from tools.qa.area_profiles import FIRST, NEW_YEAR, ApiRun, AreaProfile, BehaveRun, Get, ScreenRun, Shot
from tools.qa.page_steps import Step, click, go, narrow

LIST = "/admin/partners"
API = "/api/admin/partners"
EDIT = click("[data-pl-edit]")
ROW = click(".foms-pl__pick")
SAVE_BOX = click("[data-pl-save-open]")
CLOSE_SAVE_BOX = click("[data-pl-save-cancel]")
SHOTS = (
    FIRST,
    Shot("edit", "단가표 고치기", (EDIT, ROW)),
    Shot("save", "저장 창", (SAVE_BOX,)),
    Shot("list", "협력사 목록", (go(LIST),)),
    Shot("form", "명세서 양식", (go(f"{LIST}/1/statement-profile"),)))
PRESSES = (EDIT, ROW, click(".foms-pl__pick", 3), SAVE_BOX, CLOSE_SAVE_BOX, EDIT, narrow(-240), narrow(240))


def _orgs(get: Get) -> list[str]:
    """협력사 목록에 카드가 있는 곳의 번호."""
    return list(dict.fromkeys(re.findall(r'data-partner-org-id="(\d+)"', get(LIST)[1])))


def stage_addresses(get: Get) -> list[str]:
    """목록과, 협력사마다 단가표 · 양식의 화면과 자료."""
    out = [LIST]
    for org in _orgs(get):
        screens, lists = f"{LIST}/{org}", f"{API}/{org}/price-lists"
        out += [f"{screens}/price-list", f"{screens}/statement-profile", lists, f"{API}/{org}/statement-profile"]
        out += [f"{lists}/{number}" for number in re.findall(r'"id":\s*(\d+)', get(lists)[1])[:5]]
    return out


def stage_steps(get: Get, _size: str) -> list[Step]:
    """협력사마다 단가표를 열어 줄을 짚고, 양식을 연다. 저장은 누르지 않는다."""
    steps: list[Step] = []
    for org in _orgs(get)[:3]:
        steps += [go(f"{LIST}/{org}/price-list"), EDIT, ROW, SAVE_BOX, CLOSE_SAVE_BOX, go(f"{LIST}/{org}/statement-profile")]
    return [*steps, go(LIST)]


PROFILE = AreaProfile(
    page=f"{LIST}/1/price-list",  # 목록 화면은 스크립트도 CSS 도 싣지 않아 새 화면인지 알아볼 글이 없다
    root="[data-pl-root], [data-sp-root], .container:has(> [data-partner-org-id])",
    new_mark="dist/partner-admin-price-list.js",
    fixture="partner",
    tests="partner_admin.txt",
    api=(
        ApiRun("read", "partner_admin_read.txt"),
        ApiRun("read-pg", "partner_admin_read.txt", NEW_YEAR, pg=True),
        ApiRun("write", "partner_admin_write.txt"),
        ApiRun("write-pg", "partner_admin_write.txt", pg=True)),
    screens=(ScreenRun("main", "partner_admin_screens.txt"),),
    behave=(
        BehaveRun("list", "partner_admin", ("orgs", "accounts", "logo", "moves", "narrow_screens")),
        BehaveRun("sheets", "partner_admin", ("price_*", "profile"))),
    shots=SHOTS,
    phone_shots=SHOTS,
    presses=PRESSES,
    phone_presses=PRESSES,
    stage_addresses=stage_addresses,
    stage_steps=stage_steps)
