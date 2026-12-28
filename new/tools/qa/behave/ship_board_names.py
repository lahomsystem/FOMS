"""출고 일정판: 시공자를 고르는 이름판과 상차지 고르기(PC · 태블릿). 묶음은 `ship_board.py` 의 RUNS 가 부른다."""
from __future__ import annotations

from tools.qa.behave.tab import Tab

PAGE = "/erp/shipment"
PC_ROW, TABLET_ROW = "#shipment-row-", "#shipment-tgrid-row-"
CELL = "[data-ship-worker-cell]"
NAME = ".foms-ship-names__nb"
TYPED = ".foms-ship-names__input"
CLOSE = '[data-ship-act="close"]'
UPDATE = "**/api/erp/shipment/update/**"
REFUSED = '{"success":false,"message":"거절 <b>글</b>"}'


def refused_and_cut(tab: Tab, act) -> None:
    """저장을 한 번은 거절하고 한 번은 끊은 뒤 서버의 답으로 되돌린다."""
    for status, body in ((403, REFUSED), (409, REFUSED), (0, "")):
        tab.answer(UPDATE, status, body)
        act()
        tab.real_answer(UPDATE)


def add_name(tab: Tab, cell: str, nth: int, name: str) -> None:
    """이름 하나를 누른다. 저장하면서 줄이 새로 그려져 이름판이 닫혔으면 다시 연다."""
    if not tab.visible(NAME).count():
        tab.click(cell)
    tab.click(NAME, nth, name, 1300)


def names_board(tab: Tab, row: str) -> None:
    """시공자가 없는 주문에 이름을 넣고, 더 넣고, 빼고, 모두 지운다. 닫는 길은 단추 · Esc · 바깥 누르기 · 같은 칸 다시 누르기다."""
    cell = f"{row}3 {CELL}"
    tab.go(PAGE)
    if not tab.click(cell):
        return
    tab.click(CLOSE)
    tab.click(cell)
    tab.key("Escape")
    tab.click(cell)
    tab.page.mouse.click(3, 3)
    tab.snap("바깥 누름")
    tab.click(cell)
    refused_and_cut(tab, lambda: add_name(tab, cell, 0, "안 되는 저장"))
    tab.reload()
    for nth in (0, 1, 0):
        add_name(tab, cell, nth, f"이름 {nth}")
    if not tab.visible(NAME).count():
        tab.click(cell)
    if tab.visible('[data-ship-act="clear"]').count():
        tab.click('[data-ship-act="clear"]', ms=1300)
    tab.reload("저장이 남았는지")


def type_name(tab: Tab, row: str) -> None:
    """목록에 없는 이름을 직접 써서 넣는다."""
    tab.click(f"{row}3 {CELL}")
    if not tab.visible(TYPED).count():
        tab.click('[data-ship-act="write"]')
    tab.click('[data-ship-act="add"]', name="빈 이름")
    tab.page.locator(TYPED).first.fill(" 시험손글씨 ")
    tab.click('[data-ship-act="add"]', name="쓴 이름", ms=1300)
    tab.reload("쓴 이름이 남았는지")


def pc_names(tab: Tab) -> None:
    names_board(tab, PC_ROW)
    type_name(tab, PC_ROW)


def tab_names(tab: Tab) -> None:
    names_board(tab, TABLET_ROW)
    type_name(tab, TABLET_ROW)


def pc_items(tab: Tab) -> None:
    """품목이 둘인 주문: 품목을 골라 따로 넣기 · 별도 시공 이름."""
    tab.go(PAGE)
    for order in (1, 2):
        cell = f"{PC_ROW}{order} {CELL}"
        if not tab.click(cell):
            continue
        for nth in (0, 1, 0):
            if tab.visible(f'[data-iw-chk="{nth}"]').count():
                tab.click(f'[data-iw-chk="{nth}"]')
        tab.click(NAME, 1, "품목에 넣은 이름", 1300)
        if not tab.visible(NAME).count():
            tab.click(cell)
        if tab.visible(f"{NAME}--sep").count():
            tab.click(f"{NAME}--sep", ms=1300)
        tab.reload(f"주문 {order} 다시")


def loads(tab: Tab, row: str) -> None:
    """상차지: 한 줄 고르기 · 모두 고르기 · 두 곳. 처음 세 번은 거절당하거나 끊긴다."""
    pick, unfold = f'{row}9 [data-load-pick][aria-pressed="false"]', f"{row}9 [data-ship-expand]"

    def choose(name: str) -> None:
        """눌리지 않은 단추를 골라 늘 값이 바뀌게 한다. 태블릿은 줄을 펼쳐야 고를 수 있고, 저장하면 다시 접히기도 한다."""
        if row == TABLET_ROW and not tab.visible(pick).count():
            tab.click(unfold)
        tab.click(pick, 0, name, 1000)

    tab.go(PAGE)
    refused_and_cut(tab, lambda: choose("안 되는 상차"))
    for nth in range(4):
        choose(f"상차 {nth}")
    for target in ("[data-load-all]", "[data-load-both]"):
        for nth in range(min(2, tab.visible(target).count())):
            tab.click(target, nth, ms=1000)
    tab.reload("상차가 남았는지")


def pc_load(tab: Tab) -> None:
    loads(tab, PC_ROW)


def tab_load(tab: Tab) -> None:
    tab.go(PAGE)
    tab.click(f"{TABLET_ROW}9 [data-ship-expand]")
    tab.click(f"{TABLET_ROW}9 [data-ship-collapse]", name="다시 접음")
    loads(tab, TABLET_ROW)
