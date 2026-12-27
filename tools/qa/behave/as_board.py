"""AS 화면에서 누르고 적는 장면. 보는 법은 `tab.py`, 부르는 법은 `same_actions.py` 맨 위에 있다.

묶음은 서버 하나에서 차례로 돌아 앞에서 저장한 것이 뒤에 남는다. 그래서 저장하는 묶음마다 다른 주문을 쓴다.
옛 코드를 지울 때 `as_board*.py` 를 함께 지운다.
"""
from __future__ import annotations

from tools.qa.behave import as_board_hand, as_board_moves, as_board_windows
from tools.qa.behave.as_board_steps import CHART, LIST, SUBMIT, TEXT, attach, one_by_one, only, opened, row, reopens, set_value, steady_random, write
from tools.qa.behave.tab import Look, Run, Tab
from tools.qa.page_text import Screen

ROOTS = (".erp-as-dashboard", ".erp-as-installer", ".modal.show", ".offcanvas.show", ".erp-as-avail-pop", ".erp-as-clear-dialog",
         ".as-construction-worker-menu", "#saveToast", "#foms-as-camera-modal", ".foms-reason-sheet", "dialog[open]")
LOOK = Look(page=LIST, quiet=("/api/notices", "notif", "favicon"),
            screen=Screen(whole=ROOTS, texts=ROOTS, unseen=("class", "style", "hidden"), styled=True, history=True))


def pc_list(tab: Tab) -> None:
    """탭과 묶음을 누르고, 찾고, 거르고, 차례를 바꾼다."""
    only(tab, "홍길동")
    tab.click(".as-timeline-hint__dismiss")
    tab.click(".erp-as-summary-pill", 1, ms=1500)
    tab.click(".erp-as-summary-pill", 2, ms=1500)
    for word in ("이영희", "없는손님", "김철수"):
        write(tab, ".erp-as-dashboard input[name='q']", word)
        tab.click(".erp-as-dashboard .erp-pro-btn--primary", name=f"찾기 {word}", ms=1500)
    for nth in range(2):
        tab.click(".erp-as-dashboard [data-sort], .erp-as-dashboard th a", nth, ms=1500)
    tab.back()
    tab.forward()


def pc_columns(tab: Tab) -> None:
    """열 너비를 끌어 바꾸고 처음 너비로 되돌린다."""
    only(tab, "홍길동방문")
    for nth, far in ((1, 60), (4, -40)):
        handle = tab.page.locator(".col-resize-handle").nth(nth).bounding_box()
        if handle is None:
            tab.note("손잡이 없음", nth)
            continue
        x, y = handle["x"] + handle["width"] / 2, handle["y"] + 5
        tab.page.mouse.move(x, y)
        tab.page.mouse.down()
        tab.page.mouse.move(x + far, y, steps=4)
        tab.page.mouse.up()
        tab.snap(f"{nth}째 열 {far}")
    tab.reload()
    tab.click("#as-btn-reset-column-widths", ms=1500)


def pc_record_add(tab: Tab) -> None:
    """기록을 종류마다 더한다."""
    opened(tab, "홍길동방문", 1)
    for kind in ("plan", "call", "material"):
        tab.click(f'{CHART} .as-rchart-seg__btn[data-type="{kind}"]')
        write(tab, TEXT, f"시험 기록 {kind} <b>&\"'")
        tab.click(SUBMIT, name=f"{kind} 더함", ms=1500)
    tab.click(SUBMIT, name="빈 글로 더함")
    write(tab, TEXT, "글쇠로 더함")
    tab.key("Control+Enter", ms=1500, on=TEXT)
    tab.click(f"{row(1)} .as-tl-cell__expand", name="기록 접음")


def pc_record_edit(tab: Tab) -> None:
    """기록을 고치고 지운다. 새로 더한 기록은 번호가 돌릴 때마다 달라 준비물에 있던 것을 고친다."""
    opened(tab, "홍길동기록", 19)
    tab.click(f"{CHART} .as-rchart-round--closed > summary", name="지난 차수 펼침")
    seeded = f"{CHART} .as-tl-item:has-text('memo 기록입니다')"
    tab.click(f"{seeded} .as-tl-item__edit", name="고치기")
    tab.click(f"{CHART} .as-tl-item__edit-cancel")
    tab.click(f"{seeded} .as-tl-item__edit", name="다시 고치기")
    write(tab, f"{CHART} .as-tl-item__edit-form textarea", "고친 글")
    tab.click(f"{CHART} .as-tl-item__edit-form .btn-primary", name="고침 저장", ms=1500)
    tab.click(f"{CHART} .as-rchart-round--closed:not([open]) > summary", name="고친 뒤 다시 펼침")
    tab.click(f"{CHART} .as-tl-item:has-text('고친 글') .as-tl-item__delete", name="지움", ms=1500)


def pc_record_files(tab: Tab) -> None:
    """기록에 사진을 붙이고, 차례를 바꾸고, 크게 본다."""
    steady_random(tab)
    one_by_one(tab, "나.png")
    opened(tab, "홍길동기록", 19)
    tab.click(f"{CHART} .as-rchart-file", ms=1200)
    tab.key("Escape")
    tab.click(f"{CHART} .as-attach-nudge", 1, ms=1200)
    tab.click(f"{CHART} .as-kind-flip", ms=1200)
    tab.click(f'{CHART} .foms-as-kind [data-as-kind="drawing"]')
    attach(tab, f"{CHART} .as-rchart-dock__file", "파일 둘 고름", "가.png", "나.png")
    write(tab, TEXT, "사진과 함께")
    tab.click(SUBMIT, name="사진과 함께 더함", ms=3000)


def pc_verdict(tab: Tab) -> None:
    """비용과 시공 잘못을 정하고, 완결과 미결을 누른다."""
    opened(tab, "김철수유상", 7)
    tab.click(f"{CHART} .as-billing-edit")
    tab.click(".as-billing-form button", ms=1500)
    tab.click(f"{CHART} .as-fault-toggle", ms=1500)
    tab.click(f"{CHART} .as-fault-toggle", name="시공 잘못 되돌림", ms=1500)
    opened(tab, "홍길동오늘", 2)
    tab.click(f'{CHART} .as-rchart-verdict-btn[data-verdict="unresolved"]', ms=1500)
    write(tab, TEXT, "다음에 다시 감")
    tab.click(f'{CHART} .as-rchart-verdict-btn[data-verdict="unresolved"]', name="까닭을 적고 미결", ms=1500)
    tab.click(f'{CHART} .as-rchart-verdict-btn[data-verdict="resolved"]', ms=1500)


def pc_dates(tab: Tab) -> None:
    """방문 날짜와 끝난 날짜를 바꾸고 비운다."""
    only(tab, "홍길동지남")
    visit = '.erp-as-dashboard .editable-date-as[data-field="as_visit_date"]'
    set_value(tab, visit, "2026-12-21", "방문 날짜 바꿈", 1800)
    set_value(tab, visit, "", "방문 날짜 비움", 1500)
    tab.click_each(".erp-as-clear-dialog button", 1, ms=1500)
    only(tab, "홍길동대기")
    set_value(tab, '.erp-as-dashboard .editable-date-as[data-field="as_completed_date"]', "2026-12-16", "끝난 날짜 넣음", reopen=True)


def pc_marks(tab: Tab) -> None:
    """미결 · 도면 표시와 방문 가능 시간."""
    only(tab, "홍길동가능")
    tab.click(".erp-as-avail-chip")
    for target in ('[data-seg="days"][data-val="weekday"]', '[data-seg="time"][data-val="am"]'):
        tab.click(f".erp-as-avail-pop {target}")
    write(tab, ".erp-as-avail-pop__note", "경비실 <b> 들러서")
    tab.click('.erp-as-avail-pop [data-act="save"]', ms=1500)
    tab.click(".erp-as-avail-chip", name="다시 엶")
    tab.key("Escape")
    tab.click(".erp-as-avail-chip", name="또 엶")
    tab.click('.erp-as-avail-pop [data-act="clear"]', ms=1500)
    tab.click(".as-blueprint-checkbox", ms=1500)
    only(tab, "홍길동미결")
    tab.click(".as-pending-btn", ms=1500)
    tab.click(".as-pending-btn", name="미결 다시", ms=1500)


def pc_people(tab: Tab) -> None:
    """시공자를 적고, 저장된 이름을 부르고, 지운다."""
    only(tab, "김철수미정")
    tab.page.hover(".as-construction-worker-list")
    add, box = ".as-btn-add-construction-worker", ".as-construction-worker-input"
    tab.click(add)
    write(tab, box, "이영희")
    tab.key("Enter", ms=1500, on=box)
    tab.page.hover(".as-construction-worker-list")
    tab.click(add, name="둘째 칸")
    tab.click(".as-btn-load-saved-worker", ms=1200)
    tab.click(".as-construction-worker-menu__item", ms=1500)
    tab.click(".as-construction-worker-view", name="이름을 눌러 고침")
    tab.click(".as-btn-remove-construction-worker", ms=1500)


def pc_drift(tab: Tab) -> None:
    """묶은 일정이 바뀐 건에서 무시 · 다시 맞춤 · 끊기."""
    for name, does in (("바뀜", "ack"), ("둘다", "relink"), ("지워짐", "unlink")):
        only(tab, f"홍길동묶음{name}")
        reopens(tab, f".js-as-drift-{does}")


ACTS = (pc_list, pc_columns, pc_record_add, pc_record_files, pc_record_edit, pc_verdict, pc_dates, pc_marks, pc_people, pc_drift,
        *as_board_windows.ACTS, *as_board_moves.ACTS)
RUNS = [
    *(Run("admin", "pc", act) for act in ACTS),
    *(Run("admin", "phone", act) for act in as_board_hand.PHONE),
    *(Run("admin", "tablet", act) for act in as_board_hand.TABLET),
    Run("viewer", "pc", as_board_moves.pc_readonly),
]
