"""도면 전달 구역(담당 지정 · 파일 올리기 · 전달 · 전달 취소 · 수정 반영 체크)에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다.

이 구역의 새 코드는 저장 주소뿐이고 화면은 옛 틀 그대로다. 그래서 `new_mark` 에 적을 글이 없고, 새 코드가 돌았는지는
`--must-run` 이 본다. 옛 코드를 지울 때 함께 지운다.
"""
from __future__ import annotations

import re

from tools.qa.area_profiles import FIRST, ApiRun, AreaProfile, Get, ScreenRun, Shot
from tools.qa.page_steps import go

BENCH = "/erp/drawing-workbench"
OFF = ("FOMS_DRAWING_FINAL_PEN=0", "FOMS_DRAWING_REQUEST_DRAWER=0", "FOMS_INLINE_EDIT_ENABLED=0")
WAITING, SENT, ASKED = go(f"{BENCH}/10"), go(f"{BENCH}/14"), go(f"{BENCH}/16")
FINAL, FACTORY = go(f"{BENCH}/21"), go(f"{BENCH}/23")
SHOTS = (FIRST, Shot("waiting", "아직 도면을 안 보낸 주문", (WAITING,)), Shot("sent", "전달한 주문", (SENT,)),
         Shot("asked", "수정 요청을 받은 주문", (ASKED,)), Shot("final", "확정한 주문", (FINAL,)),
         Shot("factory", "생산에 들어간 주문", (FACTORY,)))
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
    tests="drawing_handoff.txt",
    api=(
        ApiRun("all", "drawing_handoff_api.txt"),
        ApiRun("all-pg", "drawing_handoff_api.txt", pg=True),
        ApiRun("closed", "drawing_handoff_closed.txt", env=OFF)),
    screens=(
        ScreenRun("panel", "drawing_handoff_screens.txt", ("pc", "tablet")),
        ScreenRun("hand", "drawing_handoff_screens_phone.txt", ("phone",))),
    shots=SHOTS,
    phone_shots=SHOTS,
    presses=(WAITING, SENT, ASKED, FINAL, FACTORY),
    phone_presses=(WAITING, SENT, ASKED, FINAL, FACTORY),
    stage_addresses=stage_addresses,
    # 스테이징에는 준비물의 주문 번호가 없다. 열어 보기만 한다.
    stage_steps=lambda get, size: [])
