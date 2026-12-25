"""생산 현장 화면에서 누르고 적는 장면. 보는 법은 `tab.py`, 부르는 법은 `same_actions.py` 맨 위에 있다. 생산 화면의 옛 코드를 지울 때 함께 지운다.

이름은 다섯으로 시작한다: board_(도면 카드) · steps_(남은 공정 탭) · sheet_(작업 시트의 공장 · 날짜별 제작 완료) · pen_(도면에 쓰는 펜) ·
ask_(도면팀에 수정 요청). 도면 카드는 여기에, 나머지는 옆의 `production_floor_steps.py` 와 `production_floor_pen.py` 에 있다.
묶음은 서버 하나에서 차례로 돌아 앞에서 저장한 것이 뒤에 남는다. 그래서 저장하는 묶음마다 다른 주문을 쓰고, 카드는 주문 번호와 장 번호로 고른다.
"""
from __future__ import annotations

import json

from tools.qa.behave.production_floor_open import CLOSE, GUARD,
    HOME, MARKS, RUN, act, again, card, key, mine, parts, save, send, swap_body
from tools.qa.behave.production_floor_pen import ask_refused, ask_send, ask_with_pen, pen_lost, pen_no_right, pen_quit, pen_rewrite, pen_write
from tools.qa.behave.production_floor_steps import (
    sheet_date,
    sheet_factory,
    sheet_factory_all,
    sheet_start,
    steps_finish,
    steps_hold,
    steps_no_right,
    steps_refused,
    steps_row,
    steps_undo_refused,
)
from tools.qa.behave.tab import Look, Run, Tab
from tools.qa.page_text import Screen

WHOLE = ("[data-foms-prod-home]", "[data-foms-prod-sheet-page]", "[data-foms-reason-sheet]", "[data-foms-sheet-confirm]")
#: 새 화면이 묶음마다 남기는 시작 표시와, 펜 스크립트의 주소. 화면에 드러나지 않는다.
STARTED = ("as-done", "board", "days", "edit", "flow", "home", "pen-owners", "request", "request-image", "sheet", "sheet-date", "sheet-factory",
           "sheet-page", "sheet-rework", "step-confirm", "steps")
PEN_FILES = ("erase", "ink", "js", "live", "mag", "mag-fwd", "native", "rec", "touch", "white")
UNSEEN = ("class", "style", "hidden", *(f"data-started-{name}" for name in STARTED), *(f"data-pp-pen-{name}" for name in PEN_FILES))
LOOK = Look(page=HOME, quiet=("/api/notices", "notif", "favicon.ico", "alarms/pending", "pending-count"), rest=900,
            screen=Screen(whole=WHOLE, texts=WHOLE[:2], styled=True, unseen=UNSEEN))


def board_take(tab: Tab) -> None:
    """맡고, 끝내고, 하나씩 되돌린다. 그만두면 아무것도 저장하지 않는다."""
    parts(tab, 9)
    act(tab, card(9), "take", "그만둔 시작")
    tab.click(CLOSE, name="닫기")
    save(tab, card(9), "take", "시작")
    mine(tab)
    save(tab, card(9), "done", "완료")
    parts(tab, 9)
    tab.click('[data-pp-view="done"]', name="완료만 보기")
    save(tab, card(9), "undo", "완료 취소")
    mine(tab)
    save(tab, card(9), "release", "시작 취소")


def board_basic(tab: Tab) -> None:
    """재단 없이 '기본'으로 하고 취소한다. 다른 장은 시작해 둔다."""
    parts(tab, 9)
    save(tab, card(9), "basic", "기본")
    save(tab, card(9), "undo", "기본 취소")
    save(tab, card(9, 2), "take", "둘째 장 시작")
    again(tab)


def board_first(tab: Tab) -> None:
    """첫 도면을 시작하면 제작이 함께 시작되고, 취소하면 함께 취소된다."""
    parts(tab, 2)
    save(tab, card(2), "take", "첫 도면 시작")
    mine(tab)
    save(tab, card(2), "release", "첫 도면 시작 취소")


def board_together(tab: Tab) -> None:
    """남이 하는 도면을 같이 하고, 제 몫만 끝내고 되돌린다. 남의 도면을 제 것으로 바꾸기도 한다."""
    parts(tab, 1)
    save(tab, card(1, 2), "join", "같이 작업")
    mine(tab)
    save(tab, card(1, 2), "done", "내 몫 완료")
    parts(tab, 1)
    save(tab, card(1, 2), "undo", "내 몫 되돌리기")
    parts(tab, 10)
    save(tab, card(10), "held", "담당을 나로 바꾸기")


def board_lead(tab: Tab) -> None:
    """반장이 담당을 다른 사람으로 바꾸고, 대신 완료하고, 시작을 취소하고, 바로 완료한다."""
    parts(tab, 14)
    act(tab, card(14), "held", "남의 도면")
    tab.click('[data-pp-choice="give"]', name="받을 사람 고르기", ms=GUARD)
    tab.click("[data-pp-who]", name="첫 사람 고름")
    tab.click("[data-pp-who]", 1, name="둘째 사람 고름")
    tab.click(RUN, name="담당 바꾸기", ms=1500)
    act(tab, card(14), "held", "바뀐 도면")
    tab.click('[data-pp-choice="check"]', name="대신 완료", ms=1500)
    save(tab, card(14), "undo", "대신 완료한 것 취소")
    act(tab, card(14), "held", "다시 맡은 사람의 도면")
    tab.click('[data-pp-choice="remove"]', name="시작 취소", ms=1500)
    act(tab, card(14), "take", "아무도 안 맡은 도면")
    tab.click("[data-pp-direct]", name="바로 완료", ms=1500)
    save(tab, card(14), "undo", "완료 취소")
    again(tab)


def board_bulk(tab: Tab) -> None:
    """그날 남은 도면을 한꺼번에 '기본'으로 한다."""
    parts(tab, 33)
    act(tab, "[data-pp-pane]", "bulk", "한꺼번에")
    tab.click(CLOSE, name="닫기")
    save(tab, "[data-pp-pane]", "bulk", "한꺼번에")
    again(tab)


def board_lost(tab: Tab) -> None:
    """창을 열어 둔 사이 다른 창에서 먼저 바꿨다. 서버가 거절하고 카드는 지금 모습이 된다."""
    parts(tab, 9)
    act(tab, card(9, 3), "take", "낡은 창")
    send(tab, "먼저 기본", MARKS, {"order_id": 9, "drawing_key": key(9, 3), "part": "cut", "action": "basic", "seen": "none"})
    tab.click(RUN, name="낡은 창에서 저장", ms=1500)
    tab.click(CLOSE, name="닫기")
    act(tab, card(9, 3), "undo", "기본 취소 낡은 창")
    send(tab, "먼저 취소", MARKS, {"order_id": 9, "drawing_key": key(9, 3), "part": "cut", "action": "undo", "seen": "basic"})
    tab.click(RUN, name="이미 취소된 것을 저장", ms=1500)
    again(tab)


def board_refused(tab: Tab) -> None:
    """제 파트가 아니면 서버가 막는다. 연결이 끊기거나 고장이면 창에 까닭이 남고, 다시 누르면 된다."""
    parts(tab, 7)
    act(tab, card(7, 2), "take", "시작")
    swap_body(tab, f"**{MARKS}", {"part": "assemble"})
    tab.click(RUN, name="남의 파트라 막힘", ms=1500)
    tab.click(CLOSE, name="닫기")
    tab.page.unroute(f"**{MARKS}")
    act(tab, card(7, 2), "take", "다시 시작")
    for name, status in (("끊김", 0), ("고장", 500)):
        tab.answer(f"**{MARKS}", status, json.dumps({"success": False, "error": "저장하지 못했습니다"}))
        tab.click(RUN, name=name, ms=1500)
        tab.real_answer(f"**{MARKS}")
    tab.click(RUN, name="다시 눌러 저장", ms=1500)


def board_viewer(tab: Tab) -> None:
    """보기만 하는 사람에게는 단추가 없고, 요청을 보내도 막힌다."""
    parts(tab, 9)
    send(tab, "권한 없는 시작", MARKS, {"order_id": 9, "drawing_key": key(9, 1), "part": "cut", "action": "take", "seen": "none"})
    tab.click(f"{card(9)} [data-pp-open]", name="크게 보기")
    tab.click('[data-pp-v-step="1"]', name="다음 장")
    tab.key("Escape")


def board_on_hold(tab: Tab) -> None:
    """보류한 주문의 카드는 막힌 까닭을 보인다. 시작만 취소할 수 있다."""
    mine(tab)
    tab.click(f"{card(6)} [data-pp-why]", name="막힌 까닭")
    tab.click(f"{card(6)} [data-pp-why]", name="까닭 닫기")
    save(tab, card(6), "release", "보류 중 시작 취소")
    parts(tab, 5, "둘째 공장 카드")


def board_finish(tab: Tab) -> None:
    """검수 담당이 카드에서 제작 완료한다. 한 번은 나중에로 미룬다."""
    parts(tab, 16)
    act(tab, card(16), "finish", "미룬 제작 완료")
    tab.click(CLOSE, name="나중에")
    save(tab, card(16), "finish", "제작 완료")
    again(tab)


RUNS = [
    *(Run("cutter", "tablet", scene) for scene in (board_take, board_basic, board_first, board_together, board_lost, board_refused, board_on_hold)),
    Run("lead", "tablet", board_lead), Run("viewer", "tablet", board_viewer), Run("inspector", "tablet", board_finish),
    *(Run("lead", "tablet", scene) for scene in (
        steps_finish, steps_hold, steps_refused, steps_undo_refused, sheet_start, sheet_factory, sheet_date,
        pen_write, pen_rewrite, pen_quit, pen_lost)),
    Run("admin", "tablet", sheet_factory_all), Run("lead", "pc", steps_row), Run("cutter", "tablet", steps_no_right), Run("cutter", "tablet", pen_no_right),
    *(Run("lead", "tablet", scene) for scene in (ask_send, ask_with_pen, ask_refused)),
    Run("cutter", "tablet", board_bulk)]
