"""협력사 화면의 홈 · 출고 · 거래명세서 · 공지에서 하는 일들. 협력사 화면의 옛 코드를 지울 때 함께 지운다.

    python -X utf8 tools/qa/same_actions.py partner_portal --data partner_work …      부르는 법은 same_actions.py 맨 위
"""
from __future__ import annotations

from tools.qa.behave.partner_steps import PICKERS, QUIET, move, steady_random, visit, write
from tools.qa.behave.tab import Look, Run, Tab
from tools.qa.page_text import Screen

PAGE = "/partner"
ROOTS = (".pp-main", ".pp-notice", "#ppAddressModal", "[data-pp-day-sheet]", "[data-pp-asm]", ".flatpickr-calendar.open")
LOOK = Look(page=PAGE, screen=Screen(whole=(*ROOTS, *PICKERS), texts=(*ROOTS, *PICKERS), history=True, styled=True, unseen=("class", "style", "hidden")), quiet=QUIET)
API = "**/api/partner/**"
FILTER = "form[data-pp-autosubmit]"
APPROVE = "[data-pp-approve-url]"
#: 서버가 제대로 답하지 못할 때: 이름 · 상태 · 본문. 상태 0 은 연결이 끊긴 것이다.
REFUSALS = (
    ("끊김", 0, ""),
    ("엉뚱한 답", 502, "<p>x</p>"),
    ("거절", 409, '{"success": false, "error": "지금은 받을 수 없습니다."}'),
    ("묶음 까닭", 500, '{"success": false, "error": {"code": "x", "message": "안 됨"}}'))
#: 묶음 까닭을 옛 화면이 '[object Object]' 로 띄우던 곳에서 쓴다. 새 화면은 까닭을 제대로 보여 주니 견줄 것이 없다.
PLAIN = REFUSALS[:3]


def refused(tab: Tab, address: str, target: str, name: str, replies: tuple = REFUSALS) -> None:
    """같은 단추를 누르되 서버가 제대로 답하지 못하게 한다. 끝나면 진짜 답으로 되돌린다."""
    for how, status, body in replies:
        tab.answer(address, status, body)
        tab.click(target, name=f"{name} — {how}", ms=900)
        tab.real_answer(address)


def say_no(tab: Tab, target: str, name: str) -> None:
    """확인 창에서 '아니오'를 고른다. 다시 누를 때는 '예'가 된다."""
    tab.page.evaluate("window.confirmBefore = window.confirm; window.confirm = question => { console.warn('물음 ' + question); return false; }")
    tab.click(target, name=f"{name} — 아니오")
    tab.page.evaluate("window.confirm = window.confirmBefore")


def ignore_known_error(tab: Tab) -> None:
    """옛 화면은 날 창을 닫을 때마다 콘솔에 오류 하나를 남긴다. 화면은 똑같이 움직이니 그 글만 적지 않는다."""
    tab.page.evaluate("""window.addEventListener('error', event => {
      if (event.message.includes("null (setting 'hidden')")) event.preventDefault();
    })""")


def filters(tab: Tab) -> None:
    """목록을 찾고 단계 · 담당 · 내 차례로 거른다. 줄과 줄 안의 고리로 주문을 연다.

    주문 화면은 닫힌 도면 칸의 작은 그림을 미리 받기도 하고 칸을 열 때 받기도 한다. 칸을 감추는 때와 첫 그리기의 차례에 달린 일이라 받은 그림은 적지 않는다.
    """
    visit(tab, PAGE, "처음")
    write(tab, f"{FILTER} [name=q]", "10")
    move(tab, f"{FILTER} [type=submit]", "찾기")
    move(tab, f"{FILTER} a", "초기화")
    for name in ("stage", "manager"):
        tab.pick(f"{FILTER} [name={name}]", 1, name=f"{name} 고르기", ms=1500)
        visit(tab, PAGE, "다시 처음")
    for name in ("turn", "mine"):
        move(tab, f"{FILTER} [name={name}]", f"{name} 켜기")
        move(tab, f"{FILTER} [name={name}]", f"{name} 끄기")
    for nth in range(2):
        visit(tab, f"{PAGE}?view=orders", "주문 목록")
        move(tab, "[data-pp-row-href] td:nth-child(5)", "줄로 열기", nth, merge="")
    visit(tab, PAGE, "다시 처음")
    move(tab, "[data-pp-row-href] a", "고리로 열기", merge="")


def approve(tab: Tab) -> None:
    """내 차례 카드에서 도면을 크게 보고 승인한다. 카드는 휴대폰에만 있다."""
    steady_random(tab)
    visit(tab, f"{PAGE}?turn=1", "내 차례")
    tab.click("[data-foms-lightbox-src]", name="도면 크게")
    tab.key("ArrowRight", "다음 도면")
    tab.key("Escape", "닫기")
    say_no(tab, APPROVE, "승인")
    refused(tab, API, APPROVE, "승인")
    tab.click(APPROVE, name="승인", ms=1800)


def contact(tab: Tab) -> None:
    """내 연락처를 고친다."""
    visit(tab, PAGE, "처음")
    for name, number in (("빈 번호", " "), ("글자 번호", "가나")):
        write(tab, ".pp-me [name=contact_phone]", number)
        tab.click(".pp-me button", name=name)
    write(tab, ".pp-me [name=contact_phone]", " 010-0000-0001 ")
    refused(tab, API, ".pp-me button", "번호 저장")
    tab.click(".pp-me button", name="번호 저장", ms=1200)


def calendar(tab: Tab) -> None:
    """휴대폰 홈의 시공 달력: 날 창을 열고 옮기고 주문으로 간다. 찾기도 한다."""
    visit(tab, PAGE, "처음")
    ignore_known_error(tab)
    close = ".foms-tower__sheet-icon[data-pp-sheet-close]"
    tab.click(".pp-cal__cell--own", name="우리 주문이 있는 날")
    for step in ("1", "-1"):
        tab.click(f"[data-pp-day-step='{step}']", name=f"하루 옮기기 {step}")
    tab.click(close, name="날 창 닫기")
    tab.click("[data-pp-day-tile].is-today", name="오늘")
    tab.key("Escape", "글쇠로 닫기")
    tab.click("[data-pp-day-open]", name="오늘 목록 열기")
    tab.click(close, name="오늘 목록 닫기")
    tab.click(".pp-cal__cell--own", name="우리 주문이 있는 날 다시")
    move(tab, "[data-pp-day-body] a", "날 창에서 주문으로")
    for name in ("지난달", "다음달"):
        visit(tab, PAGE, "다시 처음")
        move(tab, f".foms-tower__cal-arrow[aria-label={name}]", name)
    visit(tab, f"{PAGE}?view=orders", "주문 목록")
    write(tab, "#ppMobileSearch", "10")
    move(tab, ".erp-mobile-queue-filters__submit", "찾기")


def shipments(tab: Tab) -> None:
    """출고: 날짜 띠를 옮기고, 날을 고르고, 출고 줄로 주문을 연다."""
    visit(tab, f"{PAGE}/shipments", "출고")
    for nth in range(3):
        move(tab, ".pp-ship__day", f"날짜 띠 {nth + 1}", nth)
    for day in ("2026-12-30", "2027-03-01"):
        write(tab, "#ppShipDate", day)
        tab.snap(f"날 고르기 {day}", 1500)
    visit(tab, f"{PAGE}/shipments", "다시 출고")
    if tab.visible(".pp-ship__row").count():
        move(tab, ".pp-ship__row", "출고 줄로 열기")


def statements(tab: Tab) -> None:
    """거래명세서: 달을 옮기고, 제품을 펴고, 한 장을 열어 계좌를 베낀다."""
    visit(tab, f"{PAGE}/statements", "거래명세서")
    tab.click(".pp-st__products summary", name="제품 펴기")
    for nth, name in enumerate(("지난달", "다음 달")):
        move(tab, "a.pp-st__step", name, nth)
    visit(tab, f"{PAGE}/statements/2", "발행한 한 장")
    tab.click("[data-pp-copy]", name="계좌 베끼기", ms=900)
    ask, ack = "[data-pp-statement-ask]", "[data-pp-statement-ack]"
    tab.click(f"{ask} [type=submit]", name="글 없이 문의")
    write(tab, f"{ask} textarea", "가로가 다릅니다 <확인>")
    refused(tab, API, f"{ask} [type=submit]", "문의", PLAIN)
    tab.click(f"{ask} [type=submit]", name="문의", ms=1500)
    refused(tab, API, ack, "명세서 확인", PLAIN)
    tab.click(ack, name="명세서 확인", ms=1500)


def notice_window(tab: Tab) -> None:
    """들어오면 먼저 뜨는 공지 창을 하나씩 확인한다. 거절당하면 남는다."""
    visit(tab, PAGE, "처음")
    ok = ".pp-notice [data-pp-notice-ok]"
    refused(tab, "**/ack*", ok, "공지 창 확인")
    for _ in range(4):
        if tab.visible(ok).count():
            tab.click(ok, name="공지 창 확인", ms=1200)
    tab.click(".pp-me button", name="창이 닫힌 뒤 번호 저장", ms=1200)


def notices(tab: Tab) -> None:
    """안 읽은 공지를 하나씩 확인한다. 거절당하면 남는다."""
    visit(tab, f"{PAGE}/notices", "공지")
    refused(tab, API, "[data-pp-notice-ok]", "공지 확인")
    for _ in range(tab.visible("[data-pp-notice-ok]").count()):
        tab.click("[data-pp-notice-ok]", name="공지 확인", ms=1200)
    visit(tab, PAGE, "다 읽은 뒤 홈")


RUNS = [
    Run("a2", "pc", filters), Run("a2", "phone", approve), Run("a2", "pc", contact), Run("a2", "phone", calendar),
    Run("a2", "pc", shipments), Run("a2", "phone", shipments), Run("a2", "pc", statements),
    Run("a1", "pc", notices), Run("b1", "phone", notice_window),
]
