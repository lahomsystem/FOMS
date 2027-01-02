"""남은 공정 탭(steps_)과 작업 시트(sheet_)에서 공정을 끝내고 되돌리고, 보류하고, 공장 · 날짜별로 제작 완료하는 장면."""
from __future__ import annotations

import json

from tools.qa.behave.production_floor_open import GUARD, NO, REASON_OK, YES, again, click_and_wait, home, later, send, sheet
from tools.qa.behave.tab import Tab

#: 보류 창의 까닭과 [보류하기] · [보류 풀기].
HOLD_REASON, HOLD_OK = "label.hd-r", '[data-press="ok"]'


def pane(number: int) -> str:
    return f'[data-foms-step-pane="{number}"]'


def steps(tab: Tab, number: int, step: str) -> None:
    home(tab, f"tab=steps&step={step}&order={number}", f"남은 공정 {number}")


def finish(tab: Tab, name: str, ms: int = 2500) -> None:
    """15번의 [완료]를 누른다. 저장하면 화면이 바뀌고, 막 뜬 화면의 단추는 시계가 가야 풀린다."""
    click_and_wait(tab, f"{pane(15)} [data-foms-step-finish]", name, ms)
    later(tab)


def steps_finish(tab: Tab) -> None:
    """공정을 끝내고 바로 되돌린다. 다시 끝내고 새로 연다. 도면이 있는 주문은 도면 카드로 간다."""
    steps(tab, 15, "assemble")
    finish(tab, "완료")
    click_and_wait(tab, "[data-foms-step-undo]", "완료 취소")
    finish(tab, "다시 완료")
    again(tab)
    steps(tab, 13, "cut")
    click_and_wait(tab, f"{pane(13)} [data-foms-step-cards]", "도면 카드로 감")


def steps_row(tab: Tab) -> None:
    """PC 는 [고치기]를 켜야 줄에 완료 단추가 나온다."""
    home(tab, "tab=steps", "남은 공정")
    tab.click('[data-foms-home-steptab="inspect"]', name="검수 줄")
    click_and_wait(tab, "[data-foms-prod-edit]", "고치기 켬")
    tab.click('[data-foms-home-steptab="inspect"]', name="검수 줄")
    done = '[data-foms-home-step-done][data-order-id="15"]'
    tab.answer("**/production/steps", 500, json.dumps({"success": False, "error": "저장하지 못했습니다"}))
    tab.click(done, name="고장", ms=1500)
    tab.real_answer("**/production/steps")
    click_and_wait(tab, done, "줄의 완료")
    click_and_wait(tab, '[data-foms-prod-edit="off"]', "고치기 끔")


def hold_button(number: int, act: str = "hold") -> str:
    return f'{pane(number)} [data-hold-do="{act}"]'


def steps_hold(tab: Tab) -> None:
    """까닭을 골라 보류하고 푼다. 그만두면 그대로다."""
    steps(tab, 8, "cut")
    tab.click(hold_button(8), name="보류 창", ms=1200)
    tab.key("Escape", "그만둠")
    tab.press(hold_button(8), ms=1200)
    tab.click(HOLD_REASON, 0, name="까닭 첫째")
    click_and_wait(tab, HOLD_OK, "보류")
    tab.click(hold_button(8, "free"), name="보류 해제 창", ms=GUARD)
    tab.key("Escape", "해제를 그만둠")
    tab.press(hold_button(8, "free"), ms=GUARD)
    click_and_wait(tab, HOLD_OK, "보류 해제")


def steps_refused(tab: Tab) -> None:
    """고장 난 저장과 거절된 보류. 그사이 다른 창에서 보류해도 완료는 저장된다."""
    steps(tab, 15, "inspect")
    tab.answer("**/production/steps", 500, json.dumps({"success": False, "error": "저장하지 못했습니다"}))
    finish(tab, "고장", 1500)
    tab.real_answer("**/production/steps")
    tab.press(hold_button(15), ms=1200)
    tab.press(HOLD_REASON)
    tab.answer("**/api/orders/15/hold", 403, json.dumps({"success": False, "error": "반장만 할 수 있습니다"}))
    tab.click(HOLD_OK, name="거절된 보류", ms=1500)
    tab.real_answer("**/api/orders/15/hold")
    steps(tab, 15, "inspect")
    send(tab, "먼저 보류", "/api/orders/15/production/hold", {"active": True, "reason": "먼저 멈춤"})
    finish(tab, "보류된 줄 모르고 완료", 1500)
    send(tab, "보류 풀기", "/api/orders/15/production/hold", {"active": False})
    send(tab, "처음대로", "/api/orders/15/production/steps", {"key": "assemble", "done": False})  # 다음 장면이 이 공정을 다시 끝낸다


def steps_undo_refused(tab: Tab) -> None:
    """완료한 뒤 그사이 고장이 나 되돌리지 못한다. 다시 누르면 된다."""
    steps(tab, 15, "inspect")
    finish(tab, "완료")
    tab.answer("**/production/steps", 0, "")
    tab.click("[data-foms-step-undo]", name="끊겨서 못 되돌림", ms=1500)
    tab.real_answer("**/production/steps")
    tab.click("[data-foms-step-undo]", name="다시 되돌림", ms=2200)


def steps_no_right(tab: Tab) -> None:
    """반장이 아니면 완료와 보류 단추가 없다. 요청을 보내도 막힌다."""
    steps(tab, 15, "inspect")
    send(tab, "권한 없는 완료", "/api/orders/15/production/steps", {"key": "cut", "done": False})
    send(tab, "권한 없는 보류", "/api/orders/15/production/hold", {"active": True, "reason": "멈춤"})
    again(tab)
    steps(tab, 8, "cut")


def ask_and_save(tab: Tab, target: str, name: str) -> None:
    """작업 시트의 단추를 누르고, 묻는 창이 뜨면 그러겠다고 한다."""
    tab.click(target, name=f"{name} 누름", ms=GUARD)
    later(tab)
    if tab.visible(YES).count():
        click_and_wait(tab, YES, name)


def sheet_start(tab: Tab) -> None:
    """도면 없는 주문의 공정을 끝냈다 되돌린다. 컨펌이 끝난 주문은 제작을 시작했다 취소한다."""
    sheet(tab, 15)
    for name in ("공정 완료", "공정 되돌리기"):
        ask_and_save(tab, '[data-foms-sheet-step="assemble"]', name)
    sheet(tab, 34)
    ask_and_save(tab, '[data-tablet-sheet-action="production-start"]', "제작 시작")
    tab.click('[data-tablet-sheet-action="production-cancel"]', name="제작 시작 취소 창", ms=GUARD)
    click_and_wait(tab, REASON_OK, "제작 시작 취소")


def sheet_factory(tab: Tab) -> None:
    """공장마다 제작 완료하고 되돌린다. 보류된 줄 모르고 누르면 거절된다."""
    one = '[data-foms-sheet-factory="1"]'
    sheet(tab, 4)
    tab.click(one, name="아직 끝나지 않은 공장")
    sheet(tab, 37)
    tab.click(one, name="1공장 창", ms=GUARD)
    later(tab)
    tab.click(NO, name="그만둠")
    send(tab, "먼저 보류", "/api/orders/37/production/hold", {"active": True, "reason": "먼저 멈춤"})
    ask_and_save(tab, one, "보류된 줄 모르고 1공장 완료")
    send(tab, "보류 풀기", "/api/orders/37/production/hold", {"active": False})
    sheet(tab, 37)
    ask_and_save(tab, one, "1공장 제작 완료")
    ask_and_save(tab, one, "1공장 완료 취소")
    ask_and_save(tab, one, "1공장 다시 완료")


def sheet_factory_all(tab: Tab) -> None:
    """관리자가 남은 2공장까지 완료하고, 2공장만 다시 연다."""
    sheet(tab, 37)
    ask_and_save(tab, "[data-foms-sheet-complete]", "남은 2공장까지 제작 완료")
    ask_and_save(tab, '[data-foms-sheet-reopen="2"]', "2공장만 완료 취소")


def sheet_date(tab: Tab) -> None:
    """나눠 시공하는 주문을 날마다 제작 완료하고 되돌린다."""
    first, second = ('[data-foms-sheet-date="2026-12-17"]', '[data-foms-sheet-date="2026-12-21"]')
    sheet(tab, 3)
    tab.click(first, name="아직 끝나지 않은 날")
    sheet(tab, 36)
    tab.answer("**/production/date-done", 409, json.dumps({"success": False, "error": "그사이 도면이 바뀌었습니다"}))
    ask_and_save(tab, first, "거절된 12/17 완료")
    tab.real_answer("**/production/date-done")
    ask_and_save(tab, first, "12/17 제작 완료")
    ask_and_save(tab, first, "12/17 완료 취소")
    ask_and_save(tab, first, "12/17 다시 완료")
    ask_and_save(tab, second, "12/21 제작 완료")
