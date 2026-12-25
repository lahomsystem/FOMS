"""확정 도면 펜 구역(장 목록 · 전에 쓴 기록 · 저장)에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 옛 코드를 지울 때 함께 지운다.

이 구역의 새 코드는 저장과 읽기 주소뿐이고 화면은 옛 틀 그대로다. 그래서 `new_mark` 에 적을 글이 없고, 새 코드가 돌았는지는
`--must-run` 이 본다.
"""
from __future__ import annotations

import re

from tools.qa.area_profiles import FIRST, ApiRun, AreaProfile, Get, ScreenRun, Shot
from tools.qa.page_steps import click, go

BENCH = "/erp/drawing-workbench"
OPEN_ORDER = go(f"{BENCH}/2")  # 앞 장에 전에 쓴 펜 기록이 있는 주문
OPEN_PEN, CLOSE_PEN = click("[data-handover-pen]"), click('[data-pp-pen="cancel"]')
SECOND_SHEET, MARKER = click('[data-dw-fp-sheet="1"]'), click('[data-pp-tool="marker"]')
SHOTS = (FIRST, Shot("order", "확정한 주문", (OPEN_ORDER,)), Shot("pen", "펜 창", (OPEN_PEN,)),
         Shot("sheet", "둘째 장", (SECOND_SHEET,)))
PRESSES = (OPEN_ORDER, OPEN_PEN, SECOND_SHEET, MARKER, CLOSE_PEN)
#: 스테이징에서 물어볼 주문의 수.
STAGE_ORDERS = 40


def stage_addresses(get: Get) -> list[str]:
    """작업실 목록에 있는 주문마다 장 목록을 묻는다. 펜으로 쓸 때가 아닌 주문의 거절도 견준다."""
    numbers = dict.fromkeys(re.findall(rf"{BENCH}/(\d+)", get(f"{BENCH}?list=1")[1]))
    return [f"/api/orders/{number}/final-pen" for number in list(numbers)[:STAGE_ORDERS]]


PROFILE = AreaProfile(
    page=BENCH,
    root=".erp-pro",
    windows=".pp-view, .modal.show, dialog[open]",
    fixture="drawing",
    tests="drawing_pen.txt",
    api=(
        ApiRun("all", "drawing_pen_api.txt"),
        ApiRun("all-pg", "drawing_pen_api.txt", pg=True),
        ApiRun("closed", "drawing_pen_closed.txt", env=("FOMS_DRAWING_FINAL_PEN=0",))),
    screens=(
        ScreenRun("pen", "drawing_pen_screens.txt", ("pc", "tablet")),
        ScreenRun("hand", "drawing_pen_screens_phone.txt", ("phone",))),
    shots=SHOTS,
    phone_shots=SHOTS[:2],  # 휴대폰 화면에는 펜 단추가 없다
    presses=PRESSES,
    phone_presses=(OPEN_ORDER,),
    stage_addresses=stage_addresses,
    # 스테이징에는 준비물의 주문 번호가 없다. 열어 보기만 한다.
    stage_steps=lambda get, size: [])
