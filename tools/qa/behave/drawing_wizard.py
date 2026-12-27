"""도면 마법사에서 하는 일들. 표의 칸 · 시트 · 그림판 · 그림 · 자재표 계산 · 저장 · 내보내기 · AS 도면 · 태블릿과 휴대폰.

    python -X utf8 tools/qa/same_actions.py drawing_wizard --data drawing      부르는 법은 same_actions.py 맨 위

이 파일에는 화면 전체에 걸친 일이 있고, 그림판은 `drawing_wizard_board.py` 처럼 뜻마다 나눴다. 손은 `drawing_wizard_desk.py` 에 있다.
도면 마법사의 옛 코드를 지울 때 함께 지운다.
"""
from __future__ import annotations

from tools.qa.behave.drawing_wizard_board import (
    copy_and_paste, draw_shapes, pen_and_eraser, pick_and_move, pick_many, presets_v1, write_text)
from tools.qa.behave.drawing_wizard_desk import PICTURE_ROADS, on_both
from tools.qa.behave.drawing_wizard_people import (
    by_finger, copy_for_next_as, draw_for_as, look_at_finished, only_look, swap_screens)
from tools.qa.behave.drawing_wizard_pictures import crop_and_turn, crowded_sheet, measure_photos, sorted_by_ai, upload_and_sort
from tools.qa.behave.drawing_wizard_saving import (
    fix_in_factory, leave_and_come_back, leave_while_saving, save_and_send, save_by_itself, saved_drawings, someone_saved_first, take_files)
from tools.qa.behave.drawing_wizard_sheets import add_and_drop_sheets, bom_sums, fill_cells, fill_from_order, start_from_nothing, table_look_v1, zoom_and_help
from tools.qa.behave.drawing_wizard_slots import frame_and_size, more_menu, notes_and_stamp, sort_in_cards, tidy_into_slots
from tools.qa.behave.tab import Look, Run
from tools.qa.page_text import Screen

# 마법사가 떠 있을 때만 몸에 붙은 것을 모두 적는다. 창과 띠는 뿌리 밖에도 붙는다.
LOOK = Look(page="/erp/drawing-workbench", screen=Screen(
    whole=("body:has(#dws-root) > *",), texts=("#dws-root",),
    # 새 화면이 그림 판정 파일의 주소를 찾는 속성. 옛 화면은 스크립트 태그에서 찾았다.
    unseen=("data-head-url",), styled=True, history=True, storage="^(dws|foms\\.drawingWizard)"),
    quiet=("/api/notices", "notif", "favicon", *PICTURE_ROADS))
# `someone_saved_first` 는 아직 아무도 저장하지 않은 주문에서만 진짜 충돌이 난다. 멈춘 시계에서는 두 번 저장해도 저장한 때가 같다.
# 그래서 저장하는 것 가운데 맨 앞에 둔다. `copy_for_next_as` 는 `draw_for_as` 가 보낸 AS 도면을 확정하고 시작하므로 함께 부른다.
RUNS = [
    *(Run("drawing", "pc", act) for act in [
        *on_both(draw_shapes, write_text, pen_and_eraser, pick_and_move, pick_many, copy_and_paste), presets_v1,
        table_look_v1, *on_both(fill_cells, fill_from_order, add_and_drop_sheets, start_from_nothing, zoom_and_help, bom_sums),
        *on_both(upload_and_sort, crop_and_turn, sorted_by_ai, crowded_sheet, measure_photos),
        tidy_into_slots, sort_in_cards, notes_and_stamp, frame_and_size, more_menu,
        *on_both(someone_saved_first, save_and_send, save_by_itself, leave_and_come_back, leave_while_saving, saved_drawings, take_files, fix_in_factory),
        swap_screens, *on_both(draw_for_as), look_at_finished]),
    *(Run("admin", "pc", act) for act in on_both(copy_for_next_as)),
    *(Run(who, "pc", act) for who in ("sales", "viewer") for act in on_both(only_look)),
    *(Run("drawing", size, act) for size in ("tablet", "phone") for act in on_both(by_finger)),
]
