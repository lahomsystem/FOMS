"""재시공을 접수하고 만들고 다시 찾아가는 장면. 보는 법은 `tab.py`, 부르는 법은 `same_actions.py` 맨 위에 있다. 옛 코드를 지울 때 함께 지운다.

이름은 셋으로 시작한다: report_(휴대폰 시공 화면의 접수 · 취소) · visit_(출고 화면의 재방문 줄) · factory_(생산 첫 화면의 재시공 카드).
묶음은 서버 하나에서 차례로 돌아 앞에서 저장한 것이 뒤에 남는다. 그래서 되돌릴 수 없는 묶음마다 다른 주문을 쓴다.
"""
from __future__ import annotations

import json
from typing import Any

from tools.qa.before_after import PNG
from tools.qa.behave.partner_steps import steady_random
from tools.qa.behave.tab import Look, Run, Tab
from tools.qa.page_text import Screen
from tools.qa.profiles.remake import PAGE

SHIPMENT, HOME = "/erp/shipment", "/erp/production/home"
SHEET, OPEN, CANCEL = "[data-remake-sheet]", "[data-remake-open]", "[data-remake-cancel]"
AS_WINDOW, VISIT, CARDS = "#erpConstructionAsAcceptModal", "[data-ship-rmk]", "[data-foms-remake]"
WHOLE = (SHEET, OPEN, CANCEL, ".fld-detail__head", AS_WINDOW, VISIT, CARDS, "[data-foms-home-status]", ".fph-rm-chip")
#: 화면과 상관없이 제때 도는 다른 구역의 요청. 돌릴 때마다 차례가 바뀐다.
QUIET = ("/api/notices", "notif", "foms_shell=fragment", "favicon.ico", "pending-count", "shipment-settings", "dayoff", "prewarm")
LOOK = Look(page=PAGE, rest=900, quiet=QUIET, screen=Screen(
    whole=WHOLE, texts=(SHEET, VISIT, CARDS), unseen=("class", "style", "hidden"), styled=True))
SEND, SHUT, PHOTO_OUT = (f'[data-remake-act="{name}"]' for name in ("submit", "close", "photo-remove"))
ITEM, FILE, NOTE = f"{SHEET} .fld-rm-item", f"{SHEET} [data-remake-file]", f"{SHEET} [data-remake-note]"
START, DONE = '[data-foms-remake-step="start"]', '[data-foms-remake-step="done"]'
#: 화면을 거치지 않고 저장한다. 그동안 열어 둔 화면은 낡은 것이 된다.
SAVE_ELSEWHERE = """async ([url, body]) => {
    const answer = await fetch(url, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});
    return answer.status;
}"""


def refused(text: str) -> str:
    return json.dumps({"success": False, "error": text})


def elsewhere(tab: Tab, name: str, number: int, step: str, body: Any) -> None:
    tab.note(name, tab.page.evaluate(SAVE_ELSEWHERE, [f"/api/orders/{number}/remake/{step}", body]))


def open_first(tab: Tab, path: str) -> None:
    """한 번 먼저 열어 기기 표시를 남긴다. 그래야 휴대폰 · 태블릿 화면이 온다. 저장할 때 붙는 번호도 늘 같게 한다."""
    tab.new_page(path)
    steady_random(tab)


def on_site(tab: Tab, number: int) -> None:
    """휴대폰 현장 상세를 연다."""
    open_first(tab, PAGE)
    tab.forget()
    tab.go(f"{PAGE}?focus_order={number}", f"현장 상세 {number}")


def reason(name: str) -> str:
    return f'[data-remake-reason="{name}"]'


def pick_photos(tab: Tab, *names: str) -> None:
    """사진 칸에 파일을 넣는다."""
    files = [{"name": name, "mimeType": "image/png", "buffer": PNG} for name in names]
    tab.page.locator(FILE).set_input_files(files)
    tab.snap(f"사진 {len(names)}장 고름", 1200)


def fill_report(tab: Tab, number: int, note: str) -> None:
    """접수 창을 열어 첫 장 · 까닭 · 사진 · 내용을 채운다."""
    tab.click(OPEN, name=f"{number}번 접수 창", ms=1200)
    tab.click(ITEM, 0, name="첫 장 고름")
    tab.click(reason("make"), name="제작 잘못")
    pick_photos(tab, "a.png")
    tab.visible(NOTE).first.fill(note)


def send(tab: Tab) -> None:
    """접수하면 화면이 새로 열린다. 맨 위로 올린 뒤에 눌러 되살아나는 자리를 같게 한다."""
    tab.page.evaluate("window.scrollTo(0, 0)")
    tab.click(SEND, name="접수", ms=5000)


def report_blanks(tab: Tab) -> None:
    """덜 채우고 접수한다. 창을 닫았다 열면 처음부터 다시 적는다."""
    on_site(tab, 38)
    tab.click(OPEN, name="접수 창", ms=1200)
    tab.click(SEND, name="아무것도 안 고르고 접수")
    tab.click(ITEM, 0, name="첫 장 고름")
    tab.click(ITEM, 1, name="둘째 장 고름")
    tab.click(ITEM, 1, name="둘째 장 뺌")
    tab.click(SEND, name="까닭 없이 접수")
    for name in ("drawing", "measure", "unknown", "make"):
        tab.click(reason(name), name=f"까닭 {name}")
    tab.click('[data-remake-rest="0"]', name="전부 못 함")
    tab.click('[data-remake-rest="1"]', name="나머지는 설치")
    pick_photos(tab, "a.png", "b.png")
    tab.click(PHOTO_OUT, 0, name="한 장 뺌")
    tab.visible(NOTE).first.fill("문짝이 휘었습니다")
    tab.click(SHUT, name="닫기")
    tab.click(OPEN, name="다시 열기", ms=1200)
    tab.key("Escape")


def report_not_saved(tab: Tab) -> None:
    """접수가 안 되면 까닭을 보이고 적은 것을 남긴다. 장 목록을 못 받은 때도 본다."""
    on_site(tab, 38)
    fill_report(tab, 38, "문짝이 휘었습니다")
    for name, status in (("고장", 500), ("끊김", 0)):
        tab.answer("**/api/orders/38/remake", status, refused("지금은 접수할 수 없습니다"))
        tab.click(SEND, name=f"{name}: 접수", ms=2000)
        tab.real_answer("**/api/orders/38/remake")
    tab.click(SHUT, name="닫기")
    for name, status in (("고장", 500), ("끊김", 0)):
        tab.answer("**/api/orders/38/remake/form", status, refused("지금은 볼 수 없습니다"))
        tab.click(OPEN, name=f"{name}: 장 목록을 못 받음", ms=1200)
        tab.real_answer("**/api/orders/38/remake/form")
        tab.click(SHUT, name="닫기")


def report_cancel(tab: Tab) -> None:
    """접수하고 취소한다. 취소하면 적은 글이 옮겨진 AS 접수 창이 뜬다. 이미 접수한 주문의 낡은 창에서 또 접수해 본다."""
    on_site(tab, 39)
    fill_report(tab, 39, "서랍이 닫히지 않습니다")
    send(tab)
    tab.answer("**/api/orders/39/remake/cancel", 500, refused("지금은 취소할 수 없습니다"))
    tab.click(CANCEL, name="취소가 안 됨", ms=1500)
    tab.real_answer("**/api/orders/39/remake/cancel")
    tab.click(CANCEL, name="재시공 취소", ms=2000)
    tab.click(f'{AS_WINDOW} [data-bs-dismiss="modal"]', name="AS 창 닫기", ms=2500)


def report_too_late(tab: Tab) -> None:
    """낡은 화면에서 누른다. 그사이 접수된 주문은 또 접수하지 못하고, 공장에 넘긴 것은 취소하지 못한다."""
    on_site(tab, 38)
    fill_report(tab, 38, "문짝이 휘었습니다")
    send(tab)
    elsewhere(tab, "공장으로 넘김", 38, "decide", {"route": "factory", "decided_reason": "make"})
    tab.click(CANCEL, name="넘긴 것을 취소", ms=1500)
    tab.reload()


def row(number: int, target: str) -> str:
    return f'[data-rmk-row][data-order="{number}"] {target}'


def pick_day(tab: Tab, number: int, day: str) -> None:
    tab.visible(row(number, "[data-rmk-date]")).first.fill(day)
    tab.snap(f"{number}번 날짜 {day or '비움'}")


def visit_save(tab: Tab) -> None:
    """날짜와 기사를 골라 저장한다. 날짜가 없거나 기사가 없으면 저장하지 않는다."""
    open_first(tab, SHIPMENT)
    tab.forget()
    tab.go(SHIPMENT)
    tab.click(row(22, "[data-rmk-save]"), name="날짜 없이 저장")
    pick_day(tab, 22, "2026-12-19")
    tab.pick(row(22, "[data-rmk-time]"), "오후", name="오후 고름")
    tab.click(row(22, "[data-rmk-wk]"), name="기사 창 열기")
    for _ in range(tab.page.locator(row(22, "[data-rmk-pill].is-on")).count()):
        tab.click(row(22, "[data-rmk-pill].is-on"), name="기사 뺌")
    tab.click(row(22, "[data-rmk-save]"), name="기사 없이 저장")
    tab.click(row(22, "[data-rmk-wk]"), name="기사 창 다시 열기")
    tab.click(row(22, "[data-rmk-pill]"), 0, name="첫 기사 고름")
    tab.key("Escape")
    tab.click(row(23, "[data-rmk-wk]"), name="다른 줄의 기사 창 열기")
    tab.key("Escape")
    tab.click(row(22, "[data-rmk-save]"), name="저장", ms=5000)
    tab.reload()


def visit_change(tab: Tab) -> None:
    """이미 잡은 재방문의 날짜를 바꾼다. 저장이 안 되면 단추가 다시 눌린다."""
    open_first(tab, SHIPMENT)
    tab.forget()
    tab.go(SHIPMENT)
    pick_day(tab, 24, "2026-12-20")
    for name, status in (("고장", 500), ("끊김", 0)):
        tab.answer("**/api/orders/24/remake/visit", status, refused("지금은 저장할 수 없습니다"))
        tab.click(row(24, "[data-rmk-save]"), name=f"{name}: 저장", ms=1500)
        tab.real_answer("**/api/orders/24/remake/visit")
    tab.click(row(24, "[data-rmk-save]"), name="저장", ms=5000)
    tab.go(f"{SHIPMENT}?date=2026-12-20", "바꾼 날")


def visit_no_right(tab: Tab) -> None:
    """고칠 수 없는 사람은 보기만 한다. 막힌 단추를 억지로 풀어도 서버가 막는다."""
    open_first(tab, SHIPMENT)
    tab.forget()
    tab.go(SHIPMENT)
    tab.page.evaluate("document.querySelectorAll('[data-ship-rmk] :disabled').forEach((one) => { one.disabled = false; })")
    tab.click(row(24, "[data-rmk-wk]"), name="기사 창 열기")
    tab.click(row(24, "[data-rmk-save]"), name="막힌 저장", ms=1500)


def card(number: int, target: str) -> str:
    return f'[data-foms-remake-card][data-order-id="{number}"] {target}'


def on_home(tab: Tab) -> None:
    """생산 첫 화면을 연다."""
    open_first(tab, HOME)
    tab.forget()
    tab.go(HOME, "생산 첫 화면")


def factory_send(tab: Tab) -> None:
    """기사님이 접수한 것을 공장으로 넘겨, 아직 시작하지 않은 카드를 하나 더 만든다."""
    on_site(tab, 39)
    fill_report(tab, 39, "옆판 길이가 다릅니다")
    send(tab)
    elsewhere(tab, "공장으로 넘김", 39, "decide", {"route": "factory", "decided_reason": "make"})


def factory_not_saved(tab: Tab) -> None:
    """저장이 안 되면 카드가 그대로 남는다."""
    on_home(tab)
    for name, status in (("고장", 500), ("끊김", 0)):
        tab.answer("**/api/orders/22/remake/make", status, refused("지금은 저장할 수 없어요"))
        tab.click(card(22, START), name=f"{name}: 제작 시작", ms=1200)
        tab.click(card(22, DONE), name=f"{name}: 제작 완료", ms=1200)
        tab.real_answer("**/api/orders/22/remake/make")


def factory_done(tab: Tab) -> None:
    """시작하고 끝낸다. 시작하지 않은 카드의 [완료]는 시작까지 함께 저장한다. 다른 사람이 먼저 끝낸 카드도 누른다."""
    on_home(tab)
    tab.click(card(39, START), name="39번 제작 시작", ms=1500)
    tab.click(card(39, DONE), name="39번 제작 완료", ms=1500)
    tab.click(card(22, DONE), name="22번 시작하지 않고 완료", ms=1800)
    elsewhere(tab, "다른 화면에서 끝냄", 23, "make", {"step": "done"})
    tab.click(card(23, DONE), name="이미 끝난 카드 완료", ms=1500)
    tab.snap("알림이 사라짐", 10500)
    tab.reload()


def factory_look(tab: Tab) -> None:
    """조회 전용 계정은 카드만 보고 단추가 없다. 저장해도 서버가 막는다."""
    on_home(tab)
    elsewhere(tab, "서버가 막음", 22, "make", {"step": "start"})
    tab.reload()
    tab.go(f"{HOME}?day=2026-12-18", "다른 날")


RUNS = [
    *(Run("installer", "phone", act) for act in (report_blanks, report_not_saved, report_cancel)),
    Run("admin", "phone", report_too_late),
    Run("sales", "pc", visit_no_right),
    *(Run("admin", "pc", act) for act in (visit_save, visit_change)),
    Run("admin", "phone", factory_send),
    Run("viewer", "tablet", factory_look),
    *(Run("lead", "tablet", act) for act in (factory_not_saved, factory_done))]
