"""도면 마법사(그리는 화면 · 저장 · 임시본 · 보내기)에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다.

휴대폰에서는 마법사를 쓰지 않아 PC 와 태블릿만 본다. 옛 코드를 지울 때 함께 지운다.
"""
from __future__ import annotations

import re

from tools.qa.area_profiles import FIRST, ApiRun, AreaProfile, BehaveRun, Get, ScreenRun, Shot
from tools.qa.page_steps import go

BENCH = "/erp/drawing-workbench"
OFF = ("FOMS_DRAWING_TABLET_PC=0", "FOMS_INLINE_EDIT_ENABLED=0")
OLD_FORM, NEW_FORM = go(f"{BENCH}/31/wizard"), go(f"{BENCH}/32/wizard")
DRAFT, SENT = go(f"{BENCH}/33/wizard"), go(f"{BENCH}/34/wizard")
SHOTS = (FIRST, Shot("old", "옛 틀로 그린 도면", (OLD_FORM,)), Shot("new", "지금 틀로 그린 도면 두 장", (NEW_FORM,)),
         Shot("draft", "아직 보내지 않은 임시본이 있는 도면", (DRAFT,)), Shot("sent", "한 번 보낸 도면", (SENT,)))
#: 스테이징에서 물어볼 주문의 수.
STAGE_ORDERS = 15


def stage_addresses(get: Get) -> list[str]:
    """작업실 목록에 있는 주문마다 마법사를 연다."""
    numbers = dict.fromkeys(re.findall(rf"{BENCH}/(\d+)", get(f"{BENCH}?list=1")[1]))
    return [f"{BENCH}/{number}/wizard" for number in list(numbers)[:STAGE_ORDERS]]


PROFILE = AreaProfile(
    page=f"{BENCH}/10/wizard",
    root="body",
    windows=".modal.show, dialog[open]",
    fixture="drawing",
    tests="drawing_wizard.txt",
    api=(
        ApiRun("all", "drawing_wizard_api.txt"),
        ApiRun("all-pg", "drawing_wizard_api.txt", pg=True),
        ApiRun("closed", "drawing_wizard_closed.txt", env=OFF)),
    screens=(
        ScreenRun("panel", "drawing_wizard_screens.txt", ("pc", "tablet")),),
    behave=(
        BehaveRun("board", "drawing_wizard", ("draw_shapes*", "write_text*", "pen_*", "pick_*", "copy_and_paste*", "presets_v1")),
        BehaveRun("sheets", "drawing_wizard", ("table_look*", "fill_cells*", "fill_from*", "add_and*", "start_from*", "zoom_and*", "bom_sums*")),
        BehaveRun("pictures", "drawing_wizard", ("upload_and*", "crop_*", "sorted_by*", "crowded*", "measure_*")),
        BehaveRun("slots", "drawing_wizard", ("tidy_*", "sort_in*", "notes_*", "frame_*", "more_menu")),
        BehaveRun("saving", "drawing_wizard", ("someone_*", "save_*", "leave_*", "saved_drawings*", "take_*", "fix_in*")),
        BehaveRun("people", "drawing_wizard", ("swap_*", "draw_for*", "copy_for*", "only_look*", "look_at*", "by_finger*"))),
    shots=SHOTS,
    phone_shots=(),
    presses=(OLD_FORM, NEW_FORM, DRAFT, SENT),
    phone_presses=(),
    stage_addresses=stage_addresses,
    # 스테이징에는 준비물의 주문 번호가 없다. 열어 보기만 한다.
    stage_steps=lambda get, size: [])
