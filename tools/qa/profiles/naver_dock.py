"""주문 고치기 화면의 네이버 창에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 옛 네이버 코드를 지울 때 함께 지운다."""
from __future__ import annotations

import re
from functools import cache

from tools.qa.area_profiles import FIRST, ApiRun, AreaProfile, BehaveRun, Get, ScreenRun, Shot
from tools.qa.page_steps import Step, click, go
from tools.qa.profiles.naver_desk import DESK

#: 다른 탭으로 넘어갈 때 잠깐 도는 표시. 찍는 때에 따라 남아 있기도 해서 견주지 않는다.
SPINNER = (".spinner-border.spinner-border-sm.text-primary",)
FAB = click("#erpNaverDockFab")
CHIP = click("[data-naver-dock-open]")
SHUT = click("[data-naver-dock-close]")
CHIPS = tuple(click(f"[data-naver-dock-target={field}]") for field in ("color", "spec_width", "product_name"))
FILL = click("[data-naver-dock-fill-all]")


@cache
def orders(get: Get) -> tuple[str, ...]:
    """스테이징에 있는 네이버 주문의 번호. 주문이 된 줄을 작업대에서 열면 나오는 고치기 주소에서 찾는다."""
    lines = dict.fromkeys(re.findall(r"link_id=(\d+)", get(f"{DESK}?tab=all&status=LINKED")[1]))
    found = (re.findall(r"/edit/(\d+)", get(f"{DESK}?tab=work&link_id={line}")[1]) for line in list(lines)[:16])
    return tuple(dict.fromkeys(number for numbers in found for number in numbers))


def stage_page(get: Get) -> str:
    """네이버에서 온 첫 주문."""
    return f"/edit/{orders(get)[0]}"


def stage_addresses(get: Get) -> list[str]:
    """네이버에서 온 주문 열둘."""
    return [f"/edit/{number}" for number in orders(get)[:12]]


def stage_steps(get: Get, size: str) -> list[Step]:
    """진짜 주문 넷의 네이버 창을 연다. 휴대폰은 맨 위의 단추를 눌러야 나오고, 태블릿에는 여는 단추가 없다."""
    pages = [go(address) for address in stage_addresses(get)[1:4]]
    return pages if size != "phone" else [CHIP, SHUT, *(step for page in pages for step in (page, CHIP, SHUT))]


PROFILE = AreaProfile(
    page="/edit/12",
    stage_page=stage_page,
    stage_addresses=stage_addresses,
    stage_steps=stage_steps,
    root="#erpNaverDockPane, #erpNaverDockDrawer",
    fixture="naver_ingest",
    tests="naver_dock.txt",
    new_mark="dist/naver-dock.js",
    api=(
        ApiRun("read", "naver_dock_read.txt"),
        ApiRun("read-pg", "naver_dock_read.txt", pg=True),
        ApiRun("write", "naver_dock_write.txt"),
        ApiRun("write-pg", "naver_dock_write.txt", pg=True)),
    screens=(
        ScreenRun("pc", "naver_dock_screens_pc.txt", ("pc",), without=SPINNER),
        ScreenRun("narrow", "naver_dock_screens_narrow.txt", ("tablet", "phone"), without=SPINNER)),
    behave=(
        BehaveRun("dock", "naver_dock", ("chips", "fill_all", "marks", "phone_marks", "assign", "not_saved", "drawer")),),
    shots=(
        FIRST,
        Shot("filled", "칩을 눌러 넣음", (go("/edit/5"), *CHIPS), optional=True),  # 태블릿에서는 창이 닫혀 있어 누를 칩이 없다
        Shot("extra", "추가 상품이 있는 주문", (go("/edit/15"),))),
    phone_shots=(
        FIRST,
        Shot("drawer", "창을 엶", (FAB,)),
        Shot("extra", "추가 상품이 있는 주문", (go("/edit/15"), FAB))),
    presses=(go("/edit/5"), *CHIPS, FILL),
    phone_presses=(FAB, SHUT, go("/edit/5"), FAB, *CHIPS, SHUT))
