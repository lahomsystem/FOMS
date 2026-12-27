"""주문을 지우고 되살리는 일들: PC 휴지통과 휴대폰 삭제 창. 휴지통의 옛 코드를 지울 때 함께 지운다.

    python -X utf8 tools/qa/same_actions.py order_trash --data orders …      부르는 법은 same_actions.py 맨 위
"""
from __future__ import annotations

from tools.qa.behave.tab import Look, Run, Tab
from tools.qa.page_text import Screen

PAGE = "/trash"
WINDOW, TOAST = ".foms-mdel-layer", ".foms-mdel-toast"
LOOK = Look(page=PAGE, screen=Screen(
    whole=(".container:has([name='search'])", WINDOW, TOAST),
    texts=(".container:has([name='search'])", ".alert", WINDOW, TOAST),
    unseen=("class", "style", "hidden", "onclick", "data-otrash-confirm"), history=True, styled=True))
EVERY, RESTORE = "#select-all-trash", '[name="action"][value="restore"]'
MORE, DELETE, HOLD = "[data-foms-more-open]", "[data-mdel-open-confirm]", "[data-mdel-hold]"
UNDO = f"{TOAST} button"
#: 이만큼 누르고 있어야 지워진다(1.5초).
LONG_ENOUGH = 1900


def box(order_id: int) -> str:
    """그 주문의 고르기 칸."""
    return f'[name="selected_order"][value="{order_id}"]'


def picking(tab: Tab) -> None:
    """줄 고르기와 옵션 펼치기."""
    tab.go(PAGE)
    tab.click(box(17))
    tab.click(EVERY)
    tab.click(box(54), name="모두 고른 뒤 하나 풀기")
    tab.click(EVERY, name="모두 풀기")
    tab.click(".options-summary", name="옵션 펼치기")
    tab.click(".options-full", name="옵션 접기")


def searching(tab: Tab) -> None:
    """찾기: Enter · 단추 · 빈 말 · 없는 말 · 꺾쇠."""
    tab.go(PAGE)
    for word in ("trash_old", "54", "010-0000-0000", "없는말", "<b>", ""):
        tab.page.locator('[name="search"]').fill(word)
        tab.key("Enter", f"찾기 {word!r}", 1300, on='[name="search"]')
    tab.page.locator('[name="search"]').fill("trash")
    tab.click('.input-group [type="submit"]', name="검색 단추", ms=1300)
    tab.back()
    tab.click('.container a.btn[href="/"], .container a.btn[href*="orders"]', name="돌아가기", ms=1500)


def letter_size(tab: Tab) -> None:
    """글자 크게 · 작게 · 원래대로."""
    tab.go(PAGE)
    for button in ('[data-foms-fs-step="1"]', '[data-foms-fs-step="-1"]', "[data-foms-fs-reset]"):
        tab.click(f".container {button}")


def restore_one(tab: Tab, order_id: int) -> None:
    """하나만 골라 되살리고 휴지통을 다시 연다."""
    tab.go(PAGE)
    tab.click(box(order_id))
    tab.click(RESTORE, name=f"{order_id} 복원", ms=1500)
    tab.go(PAGE, "하나 복원한 뒤")


def restore_old(tab: Tab) -> None:
    """보관 기간이 지난 주문을 되살린다."""
    restore_one(tab, 16)


def restore_first(tab: Tab) -> None:
    """휴대폰에서 하나를 되살린다."""
    restore_one(tab, 15)


def restoring(tab: Tab) -> None:
    """되살리기: 아무것도 안 고르고 · 하나 · 남은 것 모두. 휴지통이 비므로 맨 뒤에 한다."""
    tab.go(PAGE)
    tab.click(RESTORE, name="아무것도 안 고르고 복원", ms=1500)
    restore_one(tab, 17)
    tab.click(EVERY)
    tab.click(RESTORE, name="모두 복원", ms=1500)
    tab.go(PAGE, "모두 복원한 뒤")


def restore_refused(tab: Tab) -> None:
    """복원할 때 서버가 오류를 주거나 연결이 끊긴 때."""
    for status in (500, 0):
        tab.go(PAGE)
        tab.click(box(15))
        tab.answer("**/restore_orders", status, "")
        tab.click(RESTORE, name=f"복원이 {status} 일 때", ms=1500)
        tab.real_answer("**/restore_orders")


def open_delete(tab: Tab, order_id: int, reason: str = "") -> None:
    """휴대폰 주문 상세에서 삭제 창을 열고, 까닭을 주면 고른다."""
    tab.go(f"/erp/orders/{order_id}/mobile", f"주문 {order_id}")
    tab.click(MORE)
    tab.click(DELETE)
    if reason:
        tab.click(f'[data-mdel-reason="{reason}"]')


def hold(tab: Tab, name: str, ms: int = LONG_ENOUGH) -> None:
    """삭제 단추를 그 시간만큼 누르고 있다가 뗀다."""
    tab.page.locator(HOLD).hover()
    tab.page.mouse.down()
    tab.page.wait_for_timeout(ms)
    tab.page.mouse.up()
    tab.snap(name, 2500)


def delete_window(tab: Tab) -> None:
    """삭제 창: 닫기 · 까닭마다 · 짧게 누르기 · 바깥 누르기."""
    tab.go("/erp/orders/32/mobile")
    tab.click(MORE)
    tab.click(f"{WINDOW} .foms-mdel-cancel", name="메뉴 닫기")
    open_delete(tab, 32)
    for reason in ("customer_request", "input_correction", "other"):
        tab.click(f'[data-mdel-reason="{reason}"]')
    tab.page.locator("[data-mdel-note]").fill("  ")
    tab.snap("빈칸만 적음")
    tab.page.locator("[data-mdel-note]").fill("두 번 적은 주문")
    tab.snap("까닭을 적음")
    hold(tab, "짧게 누르고 뗌", 400)
    tab.click(f"{WINDOW} .foms-mdel-cancel", name="창 닫기")


def delete_guard(tab: Tab) -> None:
    """단계마다 다른 메뉴: 진행 중인 주문 · 끝난 주문."""
    for order_id in (1, 5, 6, 8):
        tab.go(f"/erp/orders/{order_id}/mobile", f"주문 {order_id}")
        tab.click(MORE)


def delete_and_undo(tab: Tab) -> None:
    """지우고 되돌린 다음, 까닭을 적어 다시 지운다."""
    open_delete(tab, 32, "customer_request")
    hold(tab, "지움")
    tab.click(UNDO, name="되돌리기", ms=4000)
    open_delete(tab, 32, "other")
    tab.page.locator("[data-mdel-note]").fill("두 번 적은 주문")
    hold(tab, "까닭을 적고 지움")
    tab.go(PAGE, "휴지통")


def delete_by_sales(tab: Tab) -> None:
    """영업이 지우고 되돌린다."""
    open_delete(tab, 34, "customer_request")
    hold(tab, "지움")
    tab.click(UNDO, name="되돌리기", ms=4000)


def delete_refused(tab: Tab) -> None:
    """삭제가 거절되거나 연결이 끊긴 때. 되돌리기도 같다."""
    at = "**/api/orders/33/mobile-delete"
    for status, body in ((409, '{"success": false, "code": "REVISION_CONFLICT", "error": "바뀜"}'),
                         (403, '{"success": false, "error": "권한이 없습니다."}'), (500, "<h1>오류</h1>"), (0, "")):
        open_delete(tab, 33, "customer_request")
        tab.answer(at, status, body)
        hold(tab, f"삭제가 {status} 일 때")
        tab.real_answer(at)
    open_delete(tab, 33, "input_correction")
    tab.answer("**/mobile-restore", 500, '{"success": false, "error": "되돌리지 못함"}')
    hold(tab, "지움")
    tab.click(UNDO, name="되돌리기가 500 일 때", ms=1500)
    tab.real_answer("**/mobile-restore")


RUNS = [
    *(Run("admin", "pc", do) for do in (picking, searching, letter_size, restore_refused)),
    *(Run("admin", "tablet", do) for do in (picking, letter_size)),
    Run("accounting", "pc", picking), Run("admin", "phone", picking),
    Run("accounting", "pc", restore_old), Run("admin", "phone", restore_first), Run("admin", "pc", restoring),
    *(Run("admin", "phone", do) for do in (delete_window, delete_guard, delete_and_undo, delete_refused)),
    *(Run("sales", "phone", do) for do in (delete_guard, delete_by_sales)),
]
