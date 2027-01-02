"""지방 · 자가실측 주문판에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 옛 코드를 지울 때 함께 지운다."""
from __future__ import annotations

from tools.qa.area_profiles import FIRST, NEW_YEAR, ApiRun, AreaProfile, BehaveRun, ScreenRun, Shot
from tools.qa.page_steps import click
from tools.qa.real_orders import plan

OTHERS = click("button:has(#toggle-text)")
JUMP = click("#regional-jumpbar a", 2)
CARD = click("table.regional-mcards > tbody > tr")

PROFILE = AreaProfile(
    page="/regional_dashboard",
    root=".regional-dashboard, .self-measurement-dashboard",
    fixture="regional",
    tests="regional.txt",
    api=(
        ApiRun("read", "regional_read.txt"),
        ApiRun("read-new-year", "regional_read.txt", NEW_YEAR),
        ApiRun("read-pg", "regional_read.txt", NEW_YEAR, pg=True),
        ApiRun("read-phone", "regional_read.txt", phone=True),
        ApiRun("write", "regional_write.txt"),
        ApiRun("write-pg", "regional_write.txt", pg=True)),
    screens=(ScreenRun("main", "regional_screens.txt"),),
    behave=(
        BehaveRun("look", "regional", ("filters", "jumps", "search", "drawings", "share", "phone_cards")),
        BehaveRun("save", "regional", ("checks", "phone_checks", "dates", "memos", "self_board", "refused"))),
    shots=(
        FIRST,
        Shot("others", "완료된 주문도 봄", (OTHERS,)),
        Shot("jump", "아래 묶음으로 감", (JUMP,), optional=True)),
    phone_shots=(
        FIRST,
        Shot("card", "주문 카드를 펼침", (CARD,))),
    presses=(OTHERS, OTHERS, JUMP),
    phone_presses=(CARD, JUMP, CARD),
    stage_addresses=plan(
        "/regional_dashboard", "/regional_dashboard?missing=1", "/regional_dashboard?search_query={name}",
        "/regional_dashboard?search_query={tail}", "/regional_dashboard?search_query={address}",
        "/regional_dashboard?search_query={order}", "/self_measurement_dashboard", "/self_measurement_dashboard?missing=1",
        "/self_measurement_dashboard?search_query={name}", "/self_measurement_dashboard?search_query={tail}",
        "/self_measurement_dashboard?search_query={address}", "/self_measurement_dashboard?search_query={order}", most=40))
