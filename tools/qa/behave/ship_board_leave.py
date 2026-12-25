"""출고 일정판: 창이나 서랍을 연 채 화면이 갈리거나 다른 탭으로 간 뒤에도 일하는지. 묶음은 `ship_board.py` 의 RUNS 가 부른다."""
from __future__ import annotations

from tools.qa.behave.ship_board_names import PAGE, TABLET_ROW
from tools.qa.behave.ship_board_pc import SAVE
from tools.qa.behave.ship_board_recommend import APPLY, CANCEL, MODAL, OPEN
from tools.qa.behave.ship_board_works import NOTE, NOTE_SAVE, NOTE_TEXT
from tools.qa.behave.tab import Tab

OTHER = "/erp/as"
MAP = ".js-shipment-as-rec-map"


def shell_to(tab: Tab, path: str, name: str) -> None:
    """문서를 새로 열지 않고 탭만 옮긴다. 문서에 남은 창은 그대로 있다."""
    tab.page.evaluate("path => void window.FOMS_ERP_SHELL.navigateByShell(path, { bypassCache: true })", path)
    tab.snap(name, 4000)


def leave_note(tab: Tab) -> None:
    """AS 메모를 적는 중에 화면이 갈린다. 적던 글이 남고 저장된다."""
    tab.go(PAGE)
    if not tab.click(NOTE):
        return
    tab.page.locator(NOTE_TEXT).fill("화면이 갈려도 남는 글")
    shell_to(tab, PAGE, "적는 중에 화면이 갈림")
    tab.note("남은 글", tab.page.locator(NOTE_TEXT).input_value())
    tab.click(NOTE_SAVE, ms=3000)
    tab.reload("글이 저장됐는지")


def leave_sheet(tab: Tab) -> None:
    """태블릿 줄 서랍을 연 채 다른 탭으로 간다. 남은 서랍에서 시간과 상차를 고르고 저장한다."""
    tab.go(PAGE)
    if not tab.click(f"{TABLET_ROW}6 .foms-tablet-shipgrid__agency", ms=1500):
        return
    shell_to(tab, OTHER, "서랍을 연 채 다른 탭")
    for nth in (0, 1, 0):
        tab.click("[data-tablet-time-chip]", nth)
    tab.click(".foms-tablet-sheet [data-load-pick][aria-pressed='false']", ms=3000)
    tab.click(SAVE, ms=5000)
    tab.go(PAGE, "저장이 남았는지")


def open_and_go_back(tab: Tab) -> bool:
    """AS 화면에서 출고로 와 추천 창을 열고, 연 채 뒤로 간다."""
    tab.go(OTHER)
    shell_to(tab, PAGE, "출고로")
    opened = tab.click(OPEN, ms=2500)
    if opened:
        tab.back("창을 연 채 뒤로", 4000)
    return opened


def leave_recommend(tab: Tab) -> None:
    """AS 추천 창을 연 채 뒤로 간다. 남은 창에서 추가와 삭제, 지도가 눌린다. 지도 창이 덮으므로 마지막에 누른다."""
    if not open_and_go_back(tab):
        return
    tab.click(APPLY, ms=3000)
    if open_and_go_back(tab):
        tab.click(f"{MODAL} {CANCEL}", ms=3000)
        tab.click(MAP, ms=2500)
    tab.go(PAGE, "뺀 뒤")
