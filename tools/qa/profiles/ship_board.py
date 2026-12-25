"""출고 일정판 구역에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 일정판의 옛 코드를 지울 때 함께 지운다.

`presses` 는 스테이징의 진짜 자료에서도 누르므로 창을 열고 닫기만 한다. 저장하는 장면은 `behave/ship_board*.py` 에 있다.
"""
from __future__ import annotations

from tools.qa.area_profiles import FIRST, NEW_YEAR, ApiRun, AreaProfile, BehaveRun, ScreenRun, Shot
from tools.qa.page_steps import click, key, narrow

PAGE = "/erp/shipment"
ESCAPE = key("Escape")
NAMES, LOAD = "[data-ship-worker-cell]", "[data-load-pick]"
RECOMMEND = "#shipment-as-recommend-btn, [data-shipment-as-recommend-open]"
CLOSE_RECOMMEND = click("#shipmentAsRecommendModal .btn-close")
OTHER_DAY = click("#date-2026-12-17, [data-ship-day='2026-12-17']")
PHONE_TAB, PHONE_ROW = ".ship-ph-tab", "[data-ship-ph-row]"
# 옛 일정판이 스크립트 주소를 적어 두던 빈 칸. 남겨 두면 요소 수가 달라 나머지를 견주지 못한다
OLD_SCRIPT_LIST = ("#foms-chain-shipment-entry",)

PROFILE = AreaProfile(
    page=PAGE,
    root=".erp-dashboard-shipment",
    windows=".modal.show, dialog[open], .foms-ship-names, .ship-as-modal, .prb-pop, .offcanvas.show",
    fixture="shipment",
    tests="ship_board.txt",
    away="/erp/construction/dashboard",
    left_behind=("#shipmentAsRecommendModal", "#scheduleMapModal"),
    api=(
        ApiRun("read", "ship_board_read.txt"),
        ApiRun("read-pg", "ship_board_read.txt", pg=True),
        ApiRun("read-phone", "ship_board_read.txt", phone=True),
        ApiRun("read-year", "ship_board_read.txt", NEW_YEAR),
        ApiRun("write", "ship_board_write.txt"),
        ApiRun("write-pg", "ship_board_write.txt", pg=True)),
    screens=(
        ScreenRun("desk", "ship_board_screens_pc.txt", ("pc",), without=OLD_SCRIPT_LIST),
        ScreenRun("tablet", "ship_board_screens_tablet.txt", ("tablet",), without=OLD_SCRIPT_LIST),
        ScreenRun("hand", "ship_board_screens_phone.txt", ("phone",), without=OLD_SCRIPT_LIST)),
    behave=(
        BehaveRun("pc", "ship_board", ("pc_*",)),
        BehaveRun("tablet", "ship_board", ("tab_*",)),
        BehaveRun("phone", "ship_board", ("phone_*",)),
        BehaveRun("recommend", "ship_board", ("rec_*",)),
        BehaveRun("leave", "ship_board", ("leave_*",))),
    shots=(
        FIRST,
        Shot("names", "이름판", (click(NAMES),), optional=True),
        Shot("load", "상차 고르기", (ESCAPE, click(LOAD)), optional=True),
        Shot("recommend", "AS 추천", (ESCAPE, click(RECOMMEND)), optional=True)),
    phone_shots=(
        FIRST,
        Shot("all", "전체", (click(PHONE_TAB, 1),), optional=True),
        Shot("detail", "세부 창", (click(PHONE_ROW),), optional=True)),
    presses=(click(NAMES), ESCAPE, click(LOAD), ESCAPE, click(RECOMMEND), CLOSE_RECOMMEND, narrow(-240), narrow(240), OTHER_DAY),
    phone_presses=(click(PHONE_TAB, 1), click(PHONE_ROW), ESCAPE, click(PHONE_TAB)))
