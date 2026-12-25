"""과거 이력 화면에서 하는 일들. 이력 구역의 옛 코드를 지울 때 함께 지운다.

    python -X utf8 tools/qa/same_actions.py history --data board …      부르는 법은 same_actions.py 맨 위

주문 번호는 `tools/qa/fixtures/board.py` 가 넣은 차례다(146 과입금, 152 품목 넷과 사진, 163 지운 주문).
"""
from __future__ import annotations

from tools.qa.behave.board_steps import leave_and_return, patient, tap
from tools.qa.behave.tab import Look, Run, Tab
from tools.qa.page_text import Screen

PAGE = "/erp/history/"
SHELL = ".erp-history-mobile-shell"
SHEET = ".foms-tablet-sheet"
#: 셸 머리는 다른 구역 것이고 알림 수가 때에 따라 다르다. 화면 몸통만 적는다.
BODY = (".erp-history-mobile-v2", f"{SHELL} .foms-shell-desktop-only", SHEET)
LOOK = Look(page=PAGE, screen=Screen(whole=BODY, texts=BODY, history=True, storage="foms[._](tablet|fs)"),
            quiet=("/api/notices", "notif", "favicon"))
#: 2026-03-02 에 넣은 지난 주문들. 품목과 돈이 갈리는 주문(145-155)이 모두 이날 것이다.
OLD_ORDERS = f"{PAGE}?date_from=2026-03-02&date_to=2026-03-02&from_search=1"
FORM = ".erp-pro-filters-form"


@patient
def pc_filters(tab: Tab) -> None:
    tab.go(PAGE)
    for word in ("시험손님과입금", "ㅎㄴㅃㅅㅎ", "없는말", "<b>", "가나다시험"):
        tab.page.locator(f"{FORM} [name=q]").first.fill(word)
        tab.key("Enter", f"찾기 {word!r}", on=f"{FORM} [name=q]")
        if not tab.page.locator(FORM).count():
            tab.back()
    tab.page.locator(f"{FORM} [name=q]").first.fill("")
    for stage in ("DRAWING", "COMPLETED"):
        tab.pick(f"{FORM} [name=stage]", stage)
        tab.click(f"{FORM} [type=submit]")
    tab.page.locator(f"{FORM} [name=date_from]").first.fill("2026-03-05")
    tab.page.locator(f"{FORM} [name=date_to]").first.fill("2026-03-12")
    tab.click(f"{FORM} [type=submit]")
    tab.reload()


@patient
def pc_rows(tab: Tab) -> None:
    """줄을 펴고 접는다. 처음 펼 때만 사진을 받는다."""
    tab.go(OLD_ORDERS)
    for nth in range(14):
        tap(tab, ".history-chevron", nth)
    for order in (152, 152, 146):
        tap(tab, f'.history-chevron[data-order-id="{order}"]')
    tab.click('#detail-152 img')
    tab.key("Escape")
    tab.click('.history-main-row[data-order-id="146"] td', 2)


@patient
def pc_pages(tab: Tab) -> None:
    tab.go(f"{PAGE}?stage=COMPLETED")
    for nth in (1, 2, 3, 0):
        tab.click(".page-link", nth)
    tap(tab, ".history-chevron")
    tab.back()
    tab.back()
    tab.forward()


@patient
def pc_shell(tab: Tab) -> None:
    """다른 화면에 갔다가 온다. 글자 크기를 바꾸고 창 크기를 줄였다가 편다."""
    tab.go(OLD_ORDERS)
    tab.click_each(".foms-fs button", 3)
    leave_and_return(tab, '.erp-sub-nav a[href*="/erp/drawing"], a[href*="/erp/drawing"]')
    tap(tab, ".history-chevron", 1)
    tab.resize(1000, 800, "창을 줄임")
    tab.resize(390, 844, "휴대폰만큼 줄임")
    tab.resize(1440, 900, "다시 폄")
    tap(tab, ".history-chevron", 2)


@patient
def tablet_sheet(tab: Tab) -> None:
    """태블릿 가로에서 줄을 누르면 옆 창이 열린다."""
    tab.go(OLD_ORDERS)
    for order in (146, 152, 151, 153, 155):
        tab.click(f'.history-main-row[data-order-id="{order}"] td', 2)
    tab.key("Escape")
    tab.click('.history-main-row[data-order-id="145"] td', 1)
    tab.click(f"{SHEET}__close")
    tap(tab, '.history-chevron[data-order-id="146"]')
    tab.click_each(".foms-history-pcbar button", 4)
    tab.click('.history-main-row[data-order-id="150"] td', 2)
    leave_and_return(tab, f"{SHEET} .foms-tsheet-foot__btn")


@patient
def tablet_refused(tab: Tab) -> None:
    """옆 창의 답이 없을 때 · 고장일 때 · 엉뚱한 글일 때. 주소를 바로 열면 이력 화면으로 넘어간다."""
    tab.go(OLD_ORDERS)
    row, address = '.history-main-row[data-order-id="146"] td', "**/erp/history/tablet-sheet/**"
    for status, body in ((404, "없음"), (500, "고장"), (200, ""), (200, "<p>엉뚱한 글</p>")):
        tab.answer(address, status, body, "text/html")
        tab.click(row, 2, name=f"옆 창 답 {status} {body!r}")
        tab.key("Escape")
    tab.real_answer(address)
    tab.click(row, 2)
    tab.go(f"{PAGE}tablet-sheet/146", "옆 창 주소를 바로 열기")


@patient
def phone_lists(tab: Tab) -> None:
    tab.go(PAGE)
    for nth in (3, 8, 0):
        tab.click(".erp-history-stage-chips a", nth)
    tab.page.locator("#erp-history-search-q").fill("시험손님과입금")
    tab.click(".erp-mobile-queue-filters__submit")
    if not tab.page.locator(SHELL).count():
        tab.back()
    tab.go(OLD_ORDERS)
    tab.click(".erp-mobile-queue-filters__open")
    leave_and_return(tab, ".erp-history-mobile-list .foms-queue-card-v2 a")
    tab.click_each(".erp-history-mobile-list .foms-queue-card-v2 button", 6)


@patient
def phone_pages(tab: Tab) -> None:
    tab.go(f"{PAGE}?stage=COMPLETED")
    pager = ".foms-mobile-v2-dashboard nav a, .foms-mobile-v2-dashboard [class*=pager] a"
    tab.click(pager, 0)
    tab.click(pager, 1)
    tab.back()
    tab.go(f"{OLD_ORDERS}&focus_order=146", "주문 짚기")
    leave_and_return(tab, ".foms-shell-fab")


RUNS = [
    *(Run("admin", "pc", act) for act in (pc_filters, pc_rows, pc_pages, pc_shell)),
    Run("sales", "pc", pc_filters), Run("freelancer", "pc", pc_filters),
    Run("admin", "tablet", tablet_sheet), Run("viewer", "tablet", tablet_sheet), Run("admin", "tablet", tablet_refused),
    Run("admin", "phone", phone_lists), Run("sales", "phone", phone_lists), Run("admin", "phone", phone_pages),
]
