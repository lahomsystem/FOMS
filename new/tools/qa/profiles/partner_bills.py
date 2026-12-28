"""명세서 구역에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 옛 코드를 지울 때 함께 지운다."""
from __future__ import annotations

import re

from tools.qa.area_profiles import FIRST, NEW_YEAR, ApiRun, AreaProfile, BehaveRun, Get, ScreenRun, Shot
from tools.qa.page_steps import Step, click, fill, go, narrow

LIST = "/erp/partner-statements"
API = "/api/partner-statements"
SEARCH = "[data-ps-search]"
OPEN_ISSUED = click("[data-ps-issued] .foms-ps__btn")
SHOTS = (
    FIRST,
    Shot("search", "이름으로 찾기", (fill(SEARCH, "손님"),)),
    Shot("sheet", "발행한 명세서 한 장", (go(LIST), OPEN_ISSUED), optional=True),
    Shot("presets", "빼는 폭 단추", (go(f"{LIST}/width-presets"),)))
PRESSES = (fill(SEARCH, "손님"), fill(SEARCH, ""), narrow(-240), narrow(240), OPEN_ISSUED, narrow(-240), narrow(240))


def _numbers(get: Get, address: str, column: str, most: int) -> list[str]:
    """목록 답에서 그 칸에 든 번호를 겹치지 않게 앞에서부터."""
    found = re.findall(rf'"{column}":\s*(\d+)', get(address)[1])
    return list(dict.fromkeys(found))[:most]


def stage_addresses(get: Get) -> list[str]:
    """목록과 입금, 발행한 명세서와 초안 몇 장의 화면 · 자료 · 인쇄 양식."""
    out = [LIST, f"{LIST}/width-presets", f"{API}/pending", f"{API}/issued", f"{API}/fill", "/api/partner-payments"]
    for number in [*_numbers(get, f"{API}/issued", "id", 6), *_numbers(get, f"{API}/pending", "draft_id", 3)]:
        out += [f"{LIST}/{number}", f"{LIST}/{number}/print", f"{API}/{number}", f"{API}/{number}/options"]
    for order in _numbers(get, f"{API}/fill", "order_id", 3):
        out += [f"{LIST}/orders/{order}/options", f"{API}/orders/{order}/options"]
    return out


def stage_steps(get: Get, _size: str) -> list[Step]:
    """발행한 명세서 셋과 빼는 폭 단추를 연다. 저장 · 발행 · 답은 누르지 않는다."""
    sheets = [go(f"{LIST}/{number}") for number in _numbers(get, f"{API}/issued", "id", 3)]
    return [fill(SEARCH, "가"), fill(SEARCH, ""), *sheets, go(f"{LIST}/width-presets"), go(LIST)]


PROFILE = AreaProfile(
    page=LIST,
    root="[data-ps-root], [data-pse-root], [data-pof-root], [data-pwp-root]",
    new_mark="dist/partner-bills",  # 화면마다 묶음을 나눠도(partner-bills-list.js 따위) 머리는 같다
    fixture="partner_work",
    tests="partner_bills.txt",
    api=(
        ApiRun("read", "partner_bills_read.txt"),
        ApiRun("read-pg", "partner_bills_read.txt", NEW_YEAR, pg=True),
        ApiRun("write", "partner_bills_write.txt"),
        ApiRun("write-pg", "partner_bills_write.txt", NEW_YEAR, pg=True)),
    screens=(ScreenRun("main", "partner_bills_screens.txt"),),
    behave=(
        BehaveRun("list", "partner_bills", ("board", "payments", "bulk", "narrow_screens")),
        BehaveRun("sheet", "partner_bills", ("draft", "width", "options", "issued", "broken")),
        BehaveRun("fill", "partner_bills", ("fill", "presets"))),
    shots=SHOTS,
    phone_shots=SHOTS,
    presses=PRESSES,
    phone_presses=PRESSES,
    stage_addresses=stage_addresses,
    stage_steps=stage_steps)
