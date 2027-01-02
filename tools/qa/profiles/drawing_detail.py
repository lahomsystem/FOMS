"""도면 한 주문의 상세 화면과 도면 한 장 주소에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다.

옛 코드를 지울 때 함께 지운다.
"""
from __future__ import annotations

import re

from tools.qa.area_profiles import FIRST, ApiRun, AreaProfile, BehaveRun, Get, ScreenRun, Shot
from tools.qa.page_steps import go

BENCH = "/erp/drawing-workbench"
OFF = ("FOMS_DRAWING_FINAL_PEN=0", "FOMS_DRAWING_TABLET_PC=0", "FOMS_DRAWING_REQUEST_DRAWER=0", "FOMS_INLINE_EDIT_ENABLED=0")
#: 재시공은 스위치로 꺼 둔 일이다. 켜야 재시공 카드가 나오므로 눌러 볼 때는 양쪽 서버를 모두 켜고 띄운다.
REMAKE = ("FOMS_REMAKE_ENABLED=1",)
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
    tests="drawing_detail.txt",
    api=(
        ApiRun("all", "drawing_detail_api.txt"),
        ApiRun("all-pg", "drawing_detail_api.txt", pg=True),
        ApiRun("closed", "drawing_detail_closed.txt", env=OFF)),
    screens=(
        ScreenRun("panel", "drawing_detail_screens.txt", ("pc", "tablet")),
        ScreenRun("hand", "drawing_detail_screens_phone.txt", ("phone",))),
    # 묶음마다 서버를 새로 띄운다. 앞 장면이 바꾼 주문을 뒤 장면이 이어 쓰는 것은 같은 묶음에 둔다.
    behave=(
        BehaveRun("look", "drawing_detail", ("look_*", "person_*", "shell_*"), env=REMAKE),
        BehaveRun("send", "drawing_detail", ("send_*", "waiting_*"), env=REMAKE),
        BehaveRun("ask", "drawing_detail", ("ask_*", "factory_*", "order_changed", "urgent_call"), env=REMAKE),
        BehaveRun("customer", "drawing_detail", ("customer_*", "item_cancel", "pen_*"), env=REMAKE),
        BehaveRun("as", "drawing_detail", ("as_*", "remake_*"), env=REMAKE),
        BehaveRun("phone", "drawing_detail", ("phone_*", "tablet_*"), env=REMAKE),
        BehaveRun("my-tasks", "my_tasks", env=(*REMAKE, "FOMS_MY_TASKS=1"))),
    shots=SHOTS,
    phone_shots=SHOTS,
    presses=(WAITING, SENT, ASKED, FINAL, FACTORY),
    phone_presses=(WAITING, SENT, ASKED, FINAL, FACTORY),
    stage_addresses=stage_addresses,
    # 스테이징에는 준비물의 주문 번호가 없다. 열어 보기만 한다.
    stage_steps=lambda get, size: [])
