"""현황판 PC · 태블릿 화면에서 하는 일들. 현황판 구역의 옛 코드를 지울 때 함께 지운다.

    python -X utf8 tools/qa/same_actions.py board --data board …      부르는 법은 same_actions.py 맨 위

주문 번호는 `tools/qa/fixtures/board.py` 가 넣은 차례다. 휴대폰에서 하는 일은 `board_phone.py` 에 있다.
"""
from __future__ import annotations

from tools.qa.behave.board_steps import leave_and_return, patient, tap
from tools.qa.behave.tab import Look, Run, Tab
from tools.qa.page_text import Screen

PAGE = "/erp/dashboard"
SHEET = ".foms-tablet-sheet"
#: 셸 머리는 다른 구역 것이고 알림 수가 때에 따라 다르다. 화면 몸통과 창만 적는다.
BODY = (".erp-dashboard-orders", SHEET, ".modal")
LOOK = Look(page=PAGE, screen=Screen(whole=BODY, texts=BODY, history=True, storage="foms[._](tablet|fs)|erp[-_.]",
                                    unseen=("class", "style", "hidden"), styled=True),
            quiet=("/api/notices", "notif", "favicon"))
QUERY = "form:has(#f-urgent) [name=q]"
#: 태블릿 가로의 줄 목록과 PC 의 줄 목록이 다른 표다.
TABLET_ROW = ".foms-tablet-workqueue-wrap tr.erp-main-row"


def sheet_cell(order: int) -> str:
    """태블릿 표에서 그 주문 줄의 단계 칸. 첫 칸에는 고르기 상자가 있어 눌러도 옆 창이 안 바뀐다."""
    return f"{TABLET_ROW}[data-order-id='{order}'] td:nth-child(2)"


def open_detail(tab: Tab, order: int) -> None:
    """줄의 상세를 편다. 부트스트랩을 못 받은 곳에서는 그것이 할 일(펴기 신호)을 대신 보낸다."""
    box = f"#order-detail-collapse-{order}"
    if tab.page.evaluate("() => !!window.bootstrap"):
        tab.click(f'[data-bs-target="{box}"]')
        return
    if not tab.page.locator(box).count():
        tap(tab, box)
        return
    tab.page.locator(box).evaluate(
        "box => { box.classList.toggle('show'); box.dispatchEvent(new Event('show.bs.collapse', {bubbles: true})); }")
    tab.snap(f"상세 펴기 {order}")


@patient
def filters(tab: Tab) -> None:
    """찾기 · 단계 · 팀 · 경보 · 단계 지도. 못 찾으면 이력으로 넘어갔다가 돌아온다."""
    tab.go(PAGE)
    for word in ("가나", "ㄱㄴ", "하나뿐시험", "없는말없는말", "<b>"):
        tab.page.locator(QUERY).first.fill(word)
        tab.key("Enter", f"찾기 {word!r}", on=QUERY)
        if not tab.page.locator(QUERY).count():
            tab.go(PAGE)
    tab.go(PAGE)
    tab.pick("form:has(#f-urgent) [name=stage]", 3)
    tab.pick("form:has(#f-urgent) [name=team]", 2)
    tab.go(PAGE)
    for box in ("#f-urgent", "#f-has-alert", "#f-mine"):
        tab.click(box)
    tab.go(PAGE)
    for nth in range(4):
        tab.click(".erp-pro-alert", nth)
    for nth in (0, 2, 5, 2):
        tab.click(".erp-pro-pipeline__stage", nth)
    tab.back()
    tab.reload()


@patient
def pages(tab: Tab) -> None:
    tab.go(PAGE)
    for nth in (2, 0, 1):
        tab.click(".page-link", nth)
    tab.back()
    tab.back()
    tab.forward()
    leave_and_return(tab, '.erp-sub-nav a[href*="/erp/history"], a[href*="/erp/history"]')
    tab.resize(1000, 800, "창을 줄임")
    tab.resize(390, 844, "휴대폰만큼 줄임")
    tab.resize(1440, 900, "다시 폄")


@patient
def rows(tab: Tab) -> None:
    """줄의 상세를 펴고 첨부를 보고 확인 단추를 누른다."""
    tab.go(PAGE)
    for order in (198, 194, 169, 125, 198):
        open_detail(tab, order)
    tab.go(f"{PAGE}?q=%EC%8B%9C%ED%97%98%EC%86%90%EB%8B%98&from_dashboard=1&focus_order=135")
    open_detail(tab, 135)
    tab.go(PAGE)
    tap(tab, '.erp-btn-attachments-preview[data-order-id="194"]')
    tab.key("Escape")
    for nth in range(3):
        tap(tab, "#erp-grid .erp-btn-approve-team, #erp-grid .erp-btn-approve-assignee", nth)
    tab.reload()


@patient
def change_dates(tab: Tab) -> None:
    """줄에서 날짜를 바로 바꾼다. 비우기 · 서버가 거절할 때도 본다."""
    tab.go(PAGE)
    field = '#erp-grid .erp-dashboard-date-input[data-order-id="{}"][data-field="{}"]'
    for order, kind, day in ((198, "measurement_date", "2026-12-20"), (194, "scheduled_date", "2026-12-28"), (198, "measurement_date", "")):
        box = tab.page.locator(field.format(order, kind))
        if box.count():
            box.first.fill(day)
            tab.snap(f"날짜 {order} {kind} {day!r}")
        else:
            tab.note(f"날짜 칸 없음 {order} {kind}")
    tab.answer("**/api/update_order_field", 400, '{"success": false, "message": "거절"}', "application/json")
    tab.page.locator("#erp-grid .erp-dashboard-date-input").first.fill("2026-12-30")
    tab.snap("거절된 날짜")
    tab.real_answer("**/api/update_order_field")
    tab.reload()


@patient
def choose_many(tab: Tab) -> None:
    """여러 줄을 골라 상태를 바꾸고 복사한다."""
    tab.go(PAGE)
    tab.click("#erp-grid .erp-grid-order-check", 0)
    tab.click('#erp-grid td[data-label="경보"]', 1)
    tab.click("#erp-grid-bulk-apply", name="상태를 안 고르고 바꾸기")
    tab.pick("#erp-grid-bulk-status", 2)
    tab.click("#erp-grid-bulk-apply")
    tab.click("#erp-grid-select-all")
    tab.click("#erp-grid-select-all")
    tab.click("#erp-grid .erp-grid-order-check", 2)
    tab.click("#erp-grid .erp-grid-order-check", 3)
    tab.click("#erp-grid-copy-selected")


@patient
def columns(tab: Tab) -> None:
    """칸 너비를 끌어 바꾸고 되돌린다."""
    tab.go(PAGE)
    grip = tab.page.locator("#erp-grid th .erp-col-resizer")
    if grip.count():
        box = grip.nth(3).bounding_box()
        if box:
            tab.page.mouse.move(box["x"] + 2, box["y"] + 5)
            tab.page.mouse.down()
            tab.page.mouse.move(box["x"] + 82, box["y"] + 5, steps=4)
            tab.page.mouse.up()
    tab.snap("칸 너비를 끌기")
    tab.reload()
    tab.click("#erp-grid-reset-column-widths")


@patient
def sheet(tab: Tab) -> None:
    """태블릿에서 줄을 누르면 오른쪽에 붙은 창이 바뀐다."""
    tab.go(PAGE)
    for nth in (1, 5, 9, 14, 20):
        tab.click(f"{TABLET_ROW} td", nth * 6)
    for order, button in ((194, ".erp-btn-attachments-preview"), (167, ".erp-btn-approve-team"), (198, ".erp-btn-approve-assignee")):
        tab.click(sheet_cell(order))
        tap(tab, f"{SHEET} {button}")
        tab.go(PAGE)
    tab.go(f"{PAGE}?stage=DRAWING")
    tab.click(f"{TABLET_ROW} td", 2)
    leave_and_return(tab, f"{SHEET} .foms-tsheet-foot__btn--edit")
    tab.resize(820, 1180, "세로로 돌림")
    tab.resize(1180, 820, "다시 가로로")


@patient
def sheet_read_only(tab: Tab) -> None:
    """주문을 고칠 수 없는 사람의 옆 창에는 상세로 가는 링크만 나온다."""
    tab.go(PAGE)
    for order in (198, 194):
        tab.click(sheet_cell(order))
    leave_and_return(tab, f"{SHEET}__retry")


@patient
def sheet_refused(tab: Tab) -> None:
    """옆 창의 답이 없을 때 · 고장일 때 · 엉뚱한 글일 때. 다시 시도하면 살아난다."""
    address = "**/erp/dashboard/tablet-sheet/**"
    tab.go(PAGE)
    for nth, (status, body) in enumerate(((404, "없음"), (500, "고장"), (403, "막힘"), (200, ""), (200, "<p>엉뚱한 글</p>"))):
        tab.answer(address, status, body, "text/html")
        tab.click(f"{TABLET_ROW} td", (nth + 1) * 26, name=f"옆 창 답 {status} {body!r}")
    tab.answer(address, 500, "고장", "text/html")
    tab.click(sheet_cell(198))
    tab.real_answer(address)
    tap(tab, f"{SHEET}__retry")
    tab.go(f"{PAGE}/tablet-sheet/169", "옆 창 주소를 바로 열기")


RUNS = [
    *(Run("admin", "pc", act) for act in (filters, pages, rows, change_dates, choose_many, columns)),
    Run("sales", "pc", filters), Run("sales", "pc", rows), Run("drawing", "pc", rows), Run("viewer", "pc", pages),
    Run("freelancer", "pc", pages),
    Run("admin", "tablet", sheet), Run("viewer", "tablet", sheet_read_only), Run("admin", "tablet", sheet_refused),
]
