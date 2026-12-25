"""도면 고치기 구역(공장 진행 · 수정 시작과 취소 · 공장 요청 · 공장 지정)에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 옛 코드를 지울 때 함께 지운다.

이 구역의 새 코드는 저장과 읽기 주소뿐이고 화면은 옛 틀 그대로다. 그래서 `new_mark` 에 적을 글이 없고, 새 코드가 돌았는지는
`--must-run` 이 본다. 저장할 때 생산 현장에 알람이 가므로 알람을 켠 서버와 끈 서버를 따로 본다.
"""
from __future__ import annotations

import re

from tools.qa.area_profiles import FIRST, ApiRun, AreaProfile, Get, ScreenRun, Shot
from tools.qa.page_steps import click, go

BENCH = "/erp/drawing-workbench"
ALARM_ON, ALARM_OFF = ("FOMS_PRODUCTION_FLOOR_ALARM=1",), ("FOMS_PRODUCTION_FLOOR_ALARM=0",)
ASKED, FIXING = go(f"{BENCH}/24"), go(f"{BENCH}/25")
REQUESTS = go(f"{BENCH}/24?tab=requests")  # 반려 단추는 접힌 요청사항 칸에 있다
START, STOP = click('[data-dwp-act="start"]'), click('[data-dwp-act="stop"]')
REJECT = click('[data-dfr-act="reject"]')
SHOTS = (FIRST, Shot("asked", "공장이 고쳐 달라고 한 주문", (ASKED,)), Shot("start", "수정 시작 확인 창", (START,)),
         Shot("stop", "수정 취소 확인 창", (FIXING, STOP)), Shot("reject", "요청 반려 창", (REQUESTS, REJECT)))
PRESSES = (ASKED, START, FIXING, STOP, REQUESTS, REJECT)
#: 스테이징에서 물어볼 주문의 수.
STAGE_ORDERS = 40


def stage_addresses(get: Get) -> list[str]:
    """작업실 목록에 있는 주문마다 공장 진행을 묻는다."""
    numbers = dict.fromkeys(re.findall(rf"{BENCH}/(\d+)", get(f"{BENCH}?list=1")[1]))
    return [f"/api/orders/{number}/drawing/fix/progress" for number in list(numbers)[:STAGE_ORDERS]]


PROFILE = AreaProfile(
    page=BENCH,
    root=".erp-pro",
    windows=".modal.show, dialog[open]",
    fixture="drawing",
    tests="drawing_fix.txt",
    api=(
        ApiRun("all", "drawing_fix_api.txt", env=ALARM_ON),
        ApiRun("all-pg", "drawing_fix_api.txt", pg=True, env=ALARM_ON),
        ApiRun("closed", "drawing_fix_closed.txt", env=ALARM_OFF)),
    screens=(
        ScreenRun("panel", "drawing_fix_screens.txt", ("pc", "tablet")),
        ScreenRun("hand", "drawing_fix_screens_phone.txt", ("phone",))),
    shots=SHOTS,
    phone_shots=SHOTS[:2],  # 휴대폰 화면에는 고치기 단추가 없다
    presses=PRESSES,
    phone_presses=(ASKED, FIXING),
    stage_addresses=stage_addresses,
    # 스테이징에는 준비물의 주문 번호가 없다. 열어 보기만 한다.
    stage_steps=lambda get, size: [])
