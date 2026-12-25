"""주문 고치기 화면의 네이버 창에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 옛 네이버 코드를 지울 때 함께 지운다."""
from __future__ import annotations

from tools.qa.area_profiles import FIRST, ApiRun, AreaProfile, BehaveRun, ScreenRun, Shot
from tools.qa.page_steps import click, go

#: 다른 탭으로 넘어갈 때 잠깐 도는 표시. 찍는 때에 따라 남아 있기도 해서 견주지 않는다.
SPINNER = (".spinner-border.spinner-border-sm.text-primary",)
STRIP = click(".erp-naver-dispatch > summary")
FAB = click("#erpNaverDockFab")
SHUT = click("[data-naver-dock-close]")
CHIPS = tuple(click(f"[data-naver-dock-target={field}]") for field in ("color", "spec_width", "product_name"))
FILL = click("[data-naver-dock-fill-all]")

PROFILE = AreaProfile(
    page="/edit/12",
    root="#erpNaverDockPane, #erpNaverDockDrawer, .erp-naver-dispatch",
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
        BehaveRun("dock", "naver_dock", ("chips", "fill_all", "marks", "phone_marks", "assign", "not_saved", "drawer")),
        BehaveRun("strip", "naver_dock", ("strip", "strip_fails"))),
    shots=(
        FIRST,
        Shot("filled", "칩을 눌러 넣음", (go("/edit/5"), *CHIPS)),
        Shot("extra", "추가 상품이 있는 주문", (go("/edit/15"),)),
        Shot("strip", "실측 화면의 발송 띠", (go("/erp/measurement"), STRIP))),
    phone_shots=(
        FIRST,
        Shot("drawer", "창을 엶", (FAB,)),
        Shot("extra", "추가 상품이 있는 주문", (go("/edit/15"), FAB)),
        Shot("strip", "실측 화면의 발송 띠", (go("/erp/measurement"), STRIP))),
    presses=(go("/edit/5"), *CHIPS, FILL, go("/erp/measurement"), STRIP, STRIP),
    phone_presses=(FAB, SHUT, go("/edit/5"), FAB, *CHIPS, SHUT, go("/erp/measurement"), STRIP))
