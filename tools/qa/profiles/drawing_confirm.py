"""도면 확인 구역(수정 요청 · 고객컨펌 완료 · 제품 취소 · 한 장 빼기 · 고객에게 보낸 상태)에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다.

이 구역의 새 코드는 저장 주소와 작업실 화면에 넣는 값이고 화면은 옛 틀 그대로다. 그래서 `new_mark` 에 적을 글이 없고, 새 코드가
돌았는지는 `--must-run` 이 본다. 옛 코드를 지울 때 함께 지운다.
"""
from __future__ import annotations

import re

from tools.qa.area_profiles import FIRST, ApiRun, AreaProfile, Get, ScreenRun, Shot
from tools.qa.page_steps import click, go

BENCH = "/erp/drawing-workbench"
OFF = ("FOMS_INLINE_EDIT_ENABLED=0", "FOMS_SHARE_ROUND_DOC_LABEL=0")
SENT, ASKED, DONE, LESS = go(f"{BENCH}/14"), go(f"{BENCH}/16"), go(f"{BENCH}/21"), go(f"{BENCH}/22")
REMOVE = click("[data-dw-remove-one]")
SHOTS = (FIRST, Shot("sent", "전달해서 고객 확인을 기다리는 주문", (SENT,)), Shot("asked", "수정 요청을 한 주문", (ASKED,)),
         Shot("done", "확정한 주문", (DONE,)), Shot("less", "제품 하나를 취소한 주문", (LESS,)))
#: 스테이징에서 물어볼 주문의 수.
STAGE_ORDERS = 40


def stage_addresses(get: Get) -> list[str]:
    """작업실 목록에 있는 주문마다 상세 화면을 연다."""
    numbers = dict.fromkeys(re.findall(rf"{BENCH}/(\d+)", get(f"{BENCH}?list=1")[1]))
    return [f"{BENCH}/{number}" for number in list(numbers)[:STAGE_ORDERS]]


PROFILE = AreaProfile(
    page=BENCH,
    root=".erp-pro",
    windows=".modal.show, dialog[open]",
    fixture="drawing",
    tests="drawing_confirm.txt",
    api=(
        ApiRun("all", "drawing_confirm_api.txt"),
        ApiRun("all-pg", "drawing_confirm_api.txt", pg=True),
        ApiRun("closed", "drawing_confirm_closed.txt", env=OFF)),
    screens=(
        ScreenRun("panel", "drawing_confirm_screens.txt", ("pc", "tablet")),
        ScreenRun("hand", "drawing_confirm_screens_phone.txt", ("phone",))),
    shots=SHOTS,
    phone_shots=SHOTS,
    presses=(SENT, REMOVE, ASKED, DONE, LESS),
    phone_presses=(SENT, ASKED, DONE, LESS),
    stage_addresses=stage_addresses,
    # 스테이징에는 준비물의 주문 번호가 없다. 열어 보기만 한다.
    stage_steps=lambda get, size: [])
