"""도면 마법사에서 하는 일들. 표의 칸 · 시트 · 그림판 · 그림 · 자재표 계산 · 저장 · 내보내기 · AS 도면 · 태블릿과 휴대폰.

    python -X utf8 tools/qa/same_actions.py drawing_wizard --data drawing      부르는 법은 same_actions.py 맨 위

이 파일에는 화면 전체에 걸친 일이 있고, 그림판은 `drawing_wizard_board.py` 처럼 뜻마다 나눴다. 손은 `drawing_wizard_desk.py` 에 있다.
도면 마법사의 옛 코드를 지울 때 함께 지운다.
"""
from __future__ import annotations

from tools.qa.behave.drawing_wizard_board import (
    copy_and_paste, draw_shapes, pen_and_eraser, pick_and_move, pick_many, presets, write_text)
from tools.qa.behave.drawing_wizard_desk import PICTURE_ROADS, on_both
from tools.qa.behave.tab import Look, Run
from tools.qa.page_text import Screen

# 마법사가 떠 있을 때만 몸에 붙은 것을 모두 적는다. 창과 띠는 뿌리 밖에도 붙는다.
LOOK = Look(page="/erp/drawing-workbench", screen=Screen(
    whole=("body:has(#dws-root) > *",), texts=("#dws-root",), styled=True, history=True, storage="^(dws|foms\\.drawingWizard)"),
    quiet=("/api/notices", "notif", "favicon", *PICTURE_ROADS))
RUNS = [
    *(Run("drawing", "pc", act) for act in on_both(
        draw_shapes, write_text, pen_and_eraser, pick_and_move, pick_many, copy_and_paste, presets)),
]
