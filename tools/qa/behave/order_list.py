"""주문 목록에서 하는 일들. 주문 목록의 옛 코드를 지울 때 함께 지운다.

    python -X utf8 tools/qa/same_actions.py order_list --data orders …      부르는 법은 same_actions.py 맨 위
"""
from __future__ import annotations

from tools.qa.behave.tab import Look, Run, Tab
from tools.qa.page_text import Screen

PAGE = "/"
WITH_OPTIONS = "/?filter_customer_name=options"
#: 탭 그림은 브라우저가 알아서 부르는 것이라 순서가 그때그때 다르다.
LOOK = Look(page=PAGE, quiet=("/favicon.ico",), screen=Screen(
    whole=(".order-list-container",), texts=(".order-list-container", ".alert"), history=True, styled=True,
    # 인라인 스타일은 클래스로, onclick 은 data-list-confirm 으로 바꿨다. 보이는 모양은 styled 가 견준다.
    unseen=("class", "style", "hidden", "onclick", "onchange", "onsubmit", "data-list-confirm")))
ACTION, GO = "#bulk-action", "#bulk-action-btn"
SEARCH, APPLY = "#order-search-input", "#apply-column-filters-btn"
EVERY = "#select-all"


def box(order_id: int) -> str:
    """그 주문의 고르기 칸."""
    return f'[name="selected_order"][value="{order_id}"]'


def open_and_pick(tab: Tab, *orders: int) -> None:
    """옵션이 든 주문만 거른 목록을 열고 줄을 고른다."""
    tab.go(WITH_OPTIONS)
    for order_id in orders:
        tab.click(box(order_id))


def picking(tab: Tab) -> None:
    """줄 고르기: 하나씩 · 줄을 눌러 · 한꺼번에."""
    open_and_pick(tab, 50, 51)
    tab.click(box(50), name="고른 것 풀기")
    tab.click('tr[data-order-id="52"] .th-id')
    tab.click('tr[data-order-id="52"] .th-id', name="줄을 다시 누름")
    tab.click(EVERY)
    tab.click(box(53), name="모두 고른 뒤 하나 풀기")
    tab.click(EVERY, name="다시 모두")
    tab.click(EVERY, name="모두 풀기")


def opening(tab: Tab) -> None:
    """옵션과 비고 펼치기: 줄마다 · 한꺼번에."""
    tab.go(WITH_OPTIONS)
    for button in (".toggle-options", ".toggle-notes"):
        tab.click_each(button, 5)
        tab.click(button, name=f"다시 접기 {button}")
    for button in ("#toggle-all-options", "#toggle-all-notes"):
        tab.click(button)
        tab.click(button, name=f"다시 누름 {button}")


def searching(tab: Tab) -> None:
    """찾기: 단추 · Enter · 빈 말 · 없는 말 · 꺾쇠."""
    tab.go(PAGE)
    for word in ("options", "52", "010-0000-0000", "없는말", "<b>", ""):
        tab.page.locator(SEARCH).fill(word)
        tab.key("Enter", f"찾기 {word!r}", 1300, on=SEARCH)
    tab.page.locator(SEARCH).fill("received1")
    tab.click('[aria-label="전체 검색"]', ms=1300)
    tab.back()
    tab.forward()


def column_filters(tab: Tab) -> None:
    """칸 거르기: 단추 · Enter · 겹쳐 거르기 · 지우기."""
    tab.go(PAGE)
    for name, word in (("customer_name", "options"), ("options", "흰색"), ("notes", "첫 줄"), ("id", "53")):
        tab.page.locator(f'[name="filter_{name}"]').fill(word)
        tab.click(APPLY, name=f"칸 거르기 {name}", ms=1300)
    tab.click('[title="컬럼 필터 초기화"]', ms=1300)
    tab.page.locator('[name="filter_address"]').fill("서울")
    tab.key("Enter", "칸에서 Enter", 1300, on='[name="filter_address"]')
    tab.pick('[name="filter_status"]', 2, ms=1300)
    tab.click(APPLY, name="단계로 거르기", ms=1300)
    tab.click('[title="컬럼 필터 초기화"]', name="다시 지우기", ms=1300)


def column_width(tab: Tab) -> None:
    """칸 너비 손잡이를 끌고, 다시 열었을 때 그대로인지 본다."""
    tab.go(WITH_OPTIONS)
    handle = tab.page.locator(".resize-handle").nth(4)
    handle.scroll_into_view_if_needed()
    spot = handle.bounding_box()
    if not spot:
        tab.note("손잡이가 안 보임")
        return
    left, top = spot["x"] + spot["width"] / 2, spot["y"] + spot["height"] / 2
    tab.page.mouse.move(left, top)
    tab.page.mouse.down()
    tab.page.mouse.move(left + 60, top, steps=4)
    tab.snap("끄는 중")
    tab.page.mouse.up()
    tab.snap("놓음")
    tab.reload()


def narrow_window(tab: Tab) -> None:
    """창을 좁혔을 때(표가 카드로 바뀌고 머리줄이 사라진다). 태블릿과 휴대폰은 주문 현황으로 넘어가서, 좁은 모양은 PC 창을 줄여야 나온다."""
    tab.go(WITH_OPTIONS)
    tab.resize(900, 1000, "창 좁히기")
    tab.click(".toggle-options")
    tab.click(".toggle-notes")
    tab.click(box(52))
    tab.resize(1440, 900, "창 넓히기")


def letter_size(tab: Tab) -> None:
    """글자 크게 · 작게 · 원래대로."""
    tab.go(WITH_OPTIONS)
    for button in ('[data-foms-fs-step="1"]', '[data-foms-fs-step="-1"]', "[data-foms-fs-reset]"):
        tab.click(f".order-list-container {button}")
    tab.click('.order-list-container [data-foms-fs-step="1"]', name="다시 크게")
    tab.reload()


def nothing_to_do(tab: Tab) -> None:
    """고른 것이나 할 일이 없을 때 뜨는 알림."""
    tab.go(WITH_OPTIONS)
    tab.click(GO, name="아무것도 안 고르고 누름")
    tab.click(box(50))
    tab.click(GO, name="할 일을 안 고르고 누름")
    tab.pick(ACTION, "copy")
    tab.click(box(50), name="고른 것 풀기")
    tab.click(GO, name="할 일만 고르고 누름")


def bulk(tab: Tab) -> None:
    """고른 주문을 복사하고, 단계를 바꾸고, 지운다."""
    open_and_pick(tab, 50, 52)
    tab.pick(ACTION, "copy")
    tab.click(GO, name="둘 복사", ms=1500)
    open_and_pick(tab, 51)
    tab.pick(ACTION, "status_MEASURE")
    tab.click(GO, name="단계 바꾸기", ms=1500)
    open_and_pick(tab, 51, 53)
    tab.pick(ACTION, "delete")
    tab.click(GO, name="둘 지우기", ms=1500)
    tab.go("/trash", "휴지통")


def one_line(tab: Tab) -> None:
    """줄에 달린 단추: 휴지통으로 · 고치기 · 새 주문."""
    tab.go(WITH_OPTIONS)
    tab.click('[data-foms-delete-reason="50"]', ms=1500)
    tab.click('[title="수정"]', ms=5000)
    tab.back()
    tab.click('.order-list-container a[href$="/add"]', ms=5000)


def refused(tab: Tab) -> None:
    """서버가 오류를 주거나 연결이 끊겼을 때."""
    for status in (500, 403, 0):
        open_and_pick(tab, 50)
        tab.pick(ACTION, "copy")
        tab.answer("**/bulk_action", status, "")
        tab.click(GO, name=f"복사가 {status} 일 때", ms=1500)
        tab.real_answer("**/bulk_action")


RUNS = [
    *(Run("admin", "pc", do) for do in (picking, opening, searching, column_filters, column_width, narrow_window, letter_size,
                                        nothing_to_do, bulk, one_line, refused)),
    *(Run("sales", "pc", do) for do in (nothing_to_do, bulk, one_line)),
    *(Run("viewer", "pc", do) for do in (picking, bulk, one_line)),
]
