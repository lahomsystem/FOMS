"""AS 도면 구역(시작 · 파일 올리기 · 보내기 · 확인 · 고쳐 달라고 하기)에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 옛 코드를 지울 때 함께 지운다.

이 구역의 새 코드는 저장과 읽기 주소뿐이고 화면은 옛 틀 그대로다. 그래서 `new_mark` 에 적을 글이 없고, 새 코드가 돌았는지는
`--must-run` 이 본다. 이 구역을 끄는 값은 없다.
"""
from __future__ import annotations

import re

from tools.qa.area_profiles import FIRST, ApiRun, AreaProfile, Get, ScreenRun, Shot
from tools.qa.page_steps import click, go

BENCH = "/erp/drawing-workbench"
SENT, NOT_RECEIVED = go(f"{BENCH}/28"), go(f"{BENCH}/35")
OPEN_START, CLOSE_START = click("[data-dw-as-start-open]"), click("[data-dw-as-start-close]")
OPEN_REVISION = click('[data-dw-as-act="revision-open"]')
SHOTS = (FIRST, Shot("sent", "보낸 AS 도면", (SENT,)), Shot("revision", "고쳐 달라고 하는 칸", (OPEN_REVISION,)),
         Shot("start", "AS 접수하고 시작하는 칸", (NOT_RECEIVED, OPEN_START)))
PRESSES = (SENT, OPEN_REVISION, NOT_RECEIVED, OPEN_START, CLOSE_START)
#: 스테이징에서 물어볼 주문의 수.
STAGE_ORDERS = 40


def stage_addresses(get: Get) -> list[str]:
    """작업실 목록에 있는 주문마다 AS 도면을 묻는다. AS 도면이 없는 주문의 답도 견준다."""
    numbers = dict.fromkeys(re.findall(rf"{BENCH}/(\d+)", get(f"{BENCH}?list=1")[1]))
    return [f"/api/orders/{number}/drawing/as" for number in list(numbers)[:STAGE_ORDERS]]


PROFILE = AreaProfile(
    page=BENCH,
    root=".erp-pro",
    windows=".modal.show, dialog[open]",
    fixture="drawing",
    tests="drawing_as.txt",
    api=(
        ApiRun("all", "drawing_as_api.txt"),
        ApiRun("all-pg", "drawing_as_api.txt", pg=True),
        ApiRun("closed", "drawing_as_closed.txt")),
    screens=(
        ScreenRun("panel", "drawing_as_screens.txt", ("pc", "tablet")),
        ScreenRun("hand", "drawing_as_screens_phone.txt", ("phone",))),
    shots=SHOTS,
    phone_shots=SHOTS[:2],  # 휴대폰 화면에는 AS 도면 단추가 없다
    presses=PRESSES,
    phone_presses=(SENT, NOT_RECEIVED),
    stage_addresses=stage_addresses,
    # 스테이징에는 준비물의 주문 번호가 없다. 열어 보기만 한다.
    stage_steps=lambda get, size: [])
