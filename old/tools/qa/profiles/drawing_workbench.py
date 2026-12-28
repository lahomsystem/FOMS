"""도면 작업실 구역(목록 · 판 · 요청 서랍 · 끝난 주문 찾기 · 태블릿 도면 창)에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다.

옛 코드를 지울 때 함께 지운다.
"""
from __future__ import annotations

from tools.qa.area_profiles import FIRST, ApiRun, AreaProfile, BehaveRun, Get, ScreenRun, Shot
from tools.qa.page_steps import go

BENCH = "/erp/drawing-workbench"
OFF = ("FOMS_DRAWING_TABLET_PC=0", "FOMS_DRAWING_REQUEST_DRAWER=0", "FOMS_DRAWING_BOARD_B4_ENABLED=0")
LIST, ASKED, CLOSED = go(f"{BENCH}?list=1"), go(f"{BENCH}?list=1&status=RETURNED"), go(f"{BENCH}?list=1&include_confirmed=1")
SOON, FOCUS = go(f"{BENCH}?list=1&sort=schedule"), go(f"{BENCH}?focus_order=16")
SHOTS = (FIRST, Shot("list", "목록으로 본 작업실", (LIST,)), Shot("asked", "수정 요청만 거른 목록", (ASKED,)),
         Shot("closed", "확정한 주문까지 보는 목록", (CLOSED,)), Shot("soon", "시공일이 가까운 차례", (SOON,)),
         Shot("focus", "주문 하나를 짚어 연 작업실", (FOCUS,)))


def stage_addresses(get: Get) -> list[str]:
    """작업실을 판과 목록으로, 거르는 값을 하나씩 바꿔 연다."""
    asks = ("", "?list=1", "?list=1&include_confirmed=1", "?list=1&dday3=1", "?list=1&overdue=1", "?list=1&sort=schedule",
            "?list=1&status=RETURNED", "?list=1&status=TRANSFERRED", "?list=1&page=2")
    return [f"{BENCH}{ask}" for ask in asks]


PROFILE = AreaProfile(
    page=BENCH,
    root=".erp-pro",
    windows=".modal.show, dialog[open]",
    fixture="drawing",
    tests="drawing_workbench.txt",
    api=(
        ApiRun("all", "drawing_workbench_api.txt"),
        ApiRun("all-pg", "drawing_workbench_api.txt", pg=True),
        ApiRun("closed", "drawing_workbench_closed.txt", env=OFF)),
    screens=(
        ScreenRun("panel", "drawing_workbench_screens.txt", ("pc", "tablet")),
        ScreenRun("hand", "drawing_workbench_screens_phone.txt", ("phone",))),
    behave=(
        BehaveRun("board", "drawing_workbench", ("board_*", "drawer", "shell_to_order")),
        BehaveRun("list", "drawing_workbench", ("list_*",)),
        BehaveRun("hand", "drawing_workbench", ("gallery_*", "phone_*"))),
    shots=SHOTS,
    phone_shots=SHOTS,
    presses=(LIST, ASKED, CLOSED, SOON, FOCUS),
    phone_presses=(LIST, ASKED, CLOSED, SOON, FOCUS),
    stage_addresses=stage_addresses,
    # 스테이징에는 준비물의 주문 번호가 없다. 열어 보기만 한다.
    stage_steps=lambda get, size: [])
