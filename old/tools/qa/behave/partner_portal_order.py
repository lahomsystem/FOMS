"""협력사 화면의 주문 한 장에서 하는 일들: 탭 · 정보 고치기 · 보내기 · 도면 · 사진 · 품목 · 지우기 · AS 접수. 옛 코드를 지울 때 함께 지운다.

    python -X utf8 tools/qa/same_actions.py partner_portal_order --data partner_work …      부르는 법은 same_actions.py 맨 위
"""
from __future__ import annotations

from tools.qa.behave.partner_portal import LOOK, PAGE, PLAIN, refused, say_no
from tools.qa.behave.partner_portal_new import attach
from tools.qa.behave.partner_steps import settle, steady_random, visit, write
from tools.qa.behave.tab import Run, Tab

__all__ = ["LOOK", "RUNS"]

ORDERS = f"{PAGE}/orders"
WINDOW = "[data-pp-asm]"
SUBMIT = f"{WINDOW} [data-pp-asm-submit]"
CLOSE = f"{WINDOW} .modal-footer [data-pp-asm-close]"
GALLERY = f"{WINDOW} .foms-photo-capture__gallery-input"
MORE = "#ppMoreFiles"


def order(tab: Tab, number: int, name: str) -> None:
    visit(tab, f"{ORDERS}/{number}", name)


def sent(tab: Tab, target: str, name: str) -> None:
    """누르면 저장하고 화면을 새로 읽는 단추를 누르고, 다시 읽은 화면을 적는다."""
    tab.click(target, name=name, ms=1800)
    settle(tab)
    tab.snap(f"{name} — 다시 읽은 뒤", 900)


def tabs(tab: Tab) -> None:
    """단계가 다른 주문마다 탭을 모두 눌러 본다. 주소에 적힌 탭으로도 연다."""
    for number in (3, 7, 12):
        order(tab, number, f"주문 {number}")
        for name in ("drawing", "completion", "history"):
            if tab.visible(f'[data-pp-tab="{name}"]').count():
                tab.click(f'[data-pp-tab="{name}"]', name=f"탭 {name}")
    for address in ("12#completion", "7?tab=drawing"):
        visit(tab, f"{ORDERS}/{address}", f"주소로 연 탭 {address}")


def info(tab: Tab) -> None:
    """기본 정보를 고치고 담당을 바꾼다."""
    order(tab, 3, "주문")
    save, first = "[data-pp-info-save]", "[data-pp-info-key]"
    tab.click(save, name="그대로 저장", ms=1000)
    write(tab, first, "")
    tab.click(save, name="이름 없이 저장", ms=1000)
    write(tab, first, "고친손님")
    refused(tab, "**/orders/3/info", save, "정보 저장")
    sent(tab, save, "정보 저장")
    tab.pick("[data-pp-json-url] select", 1, name="담당 고르기")
    sent(tab, "[data-pp-json-url] button", "담당 바꾸기")


def push(tab: Tab) -> None:
    """실측 · 도면방에 보내고 도면을 부탁한다."""
    steady_random(tab)
    order(tab, 3, "주문")
    tab.click("[data-pp-push-preview]", name="보낼 글 보기", ms=900)
    room, ask = '[data-pp-push="measurement"]:enabled', "[data-pp-request-drawing]"
    for target, address, name in ((room, "**/orders/3/*push*", "실측방에 보내기"), (ask, "**/orders/3/*request*", "도면 부탁")):
        if tab.visible(target).count():
            say_no(tab, target, name)
            refused(tab, address, target, name)
            sent(tab, target, name)
    order(tab, 20, "못 보낸 주문")
    if tab.visible(room).count():
        sent(tab, room, "다시 보내기")


def drawing(tab: Tab) -> None:
    """도면을 받았다고 하고, 고칠 곳을 적어 보내고, 승인한다."""
    steady_random(tab)
    order(tab, 5, "도면을 기다리는 주문")
    order(tab, 7, "도면이 온 주문")
    tab.click('[data-pp-tab="drawing"]', name="도면 탭")
    form = "[data-pp-post-url] button[type=submit]"
    tab.click(form, name="빈 수정 요청")
    write(tab, "#ppRevisionNote", "1번 도면 <왼쪽> 문")
    attach(tab, "#ppRevisionPhotos", "고칠 곳 사진", "a.png", "b.png")
    say_no(tab, form, "수정 요청")
    refused(tab, "**/api/partner/orders/7/**", form, "수정 요청")
    order(tab, 7, "다시 연 주문")
    if tab.visible("[data-pp-receive-url]").count():
        sent(tab, "[data-pp-receive-url]", "도면 받음")
    say_no(tab, "[data-pp-approve-url]", "승인")
    refused(tab, "**/api/partner/orders/7/**", "[data-pp-approve-url]", "승인")
    sent(tab, "[data-pp-approve-url]", "승인")
    order(tab, 6, "수정을 요청한 주문")


def files(tab: Tab) -> None:
    """사진과 초안을 더 올리고, 올린 공통 사진을 품목에 잇는다."""
    steady_random(tab)
    order(tab, 3, "주문")
    tab.click(f"{MORE} button[type=submit]", name="고르지 않고 올리기")
    attach(tab, f"{MORE} [data-pp-photo-zone=common] [data-pp-photo-input]", "사진 고르기", "a.png", "b.png")
    attach(tab, f"{MORE} [data-pp-photo-zone=draft] [data-pp-photo-input]", "초안 고르기", "plan.png")
    sent(tab, f"{MORE} button[type=submit]", "올리기")
    order(tab, 3, "올린 뒤 다시 연 주문")
    tab.pick("[data-pp-att-link]", 1, name="품목에 잇기", ms=1800)


def items(tab: Tab) -> None:
    """품목을 더하고 고쳐 저장하고, 다시 뺀다."""
    steady_random(tab)
    order(tab, 3, "주문")
    save = "[data-pp-items-url]"
    tab.click("[data-pp-add-item]", name="품목 더하기")
    sent(tab, save, "빈 품목을 둔 채 저장")
    order(tab, 3, "저장한 뒤 다시 연 주문")
    tab.click("[data-pp-add-item]", name="다시 품목 더하기")
    last = tab.page.locator("[data-pp-item]").last.locator("input:visible, textarea:visible").first
    last.fill("새 붙박이장")
    refused(tab, "**/orders/3/items", save, "품목 저장")
    sent(tab, save, "품목 저장")
    order(tab, 3, "다시 연 주문")
    tab.click("[data-pp-remove-item]", tab.visible("[data-pp-remove-item]").count() - 1, name="품목 빼기")
    sent(tab, save, "뺀 채로 저장")


def delete(tab: Tab) -> None:
    """까닭을 적어 주문을 지운다."""
    steady_random(tab)
    order(tab, 4, "주문")
    tab.click("[data-pp-delete-open]", name="지우기 열기")
    tab.click("[data-pp-delete-cancel]", name="그만두기")
    tab.click("[data-pp-delete-open]", name="다시 열기")
    tab.click("[data-pp-delete-go]", name="까닭 없이 지우기")
    write(tab, "#ppDeleteReason", "중복으로 올림")
    refused(tab, "**/api/partner/orders/4/**", "[data-pp-delete-go]", "지우기", PLAIN)
    sent(tab, "[data-pp-delete-go]", "지우기")


def open_window(tab: Tab, number: int, name: str = "AS 창 열기") -> None:
    tab.click(f'[data-pp-as-open$="/orders/{number}/as"]', name=name, ms=1200)


def intake(tab: Tab) -> None:
    """끝난 주문에 AS 를 새로 접수한다. 사진은 고르고 차례를 바꾼다."""
    steady_random(tab)
    order(tab, 11, "끝난 주문")
    open_window(tab, 11)
    tab.click(f"{WINDOW} .btn-close", name="창 닫기")
    open_window(tab, 11, "다시 열기")
    tab.click(SUBMIT, name="빈 채로 접수")
    if tab.visible(f"{WINDOW} [data-pp-asm-picks] summary").count():
        tab.click(f"{WINDOW} [data-pp-asm-picks] summary", name="완공 사진 펴기")
        tab.click(f"{WINDOW} [data-pp-asm-pick-list] label", name="완공 사진 고르기")
    write(tab, "#ppAsContent", " 문이 안 닫힘 <b> ")
    attach(tab, GALLERY, "사진 고르기", "a.png", "b.png")
    for nth in range(min(4, tab.visible("#ppAsPreview button:enabled").count())):
        if nth < tab.visible("#ppAsPreview button:enabled").count():
            tab.click("#ppAsPreview button:enabled", nth, name=f"사진 단추 {nth + 1}")
    refused(tab, "**/orders/11/as", SUBMIT, "접수")
    sent(tab, SUBMIT, "접수")


def intake_again(tab: Tab) -> None:
    """열린 AS 를 고치고, 끝난 AS 가 있는 주문에 다시 접수하고, 못 보낸 것을 다시 보낸다."""
    steady_random(tab)
    order(tab, 12, "AS 가 열린 주문")
    open_window(tab, 12)
    tab.click(SUBMIT, name="바뀐 내용 없이 저장")
    write(tab, "#ppAsChangeNote", "문 2짝을 3짝으로")
    write(tab, "#ppAsContent", "고친 내용")
    sent(tab, SUBMIT, "고친 것 저장")
    order(tab, 13, "AS 가 끝난 주문")
    open_window(tab, 13)
    tab.click(f"{WINDOW} [data-pp-asm-load-prev]", name="지난 증상 가져오기")
    tab.click("#ppAsRecurrence", name="같은 증상")
    sent(tab, SUBMIT, "다시 접수")
    order(tab, 21, "못 보낸 주문")
    open_window(tab, 21)
    write(tab, "#ppAsContent", "문이 안 닫힘")
    tab.click(SUBMIT, name="접수", ms=2500)
    if tab.visible(CLOSE).count():
        sent(tab, CLOSE, "창 닫기")


def from_list(tab: Tab) -> None:
    """홈 목록 줄에서 AS 창을 열고 닫는다. 단추는 PC 목록에만 있다."""
    visit(tab, f"{PAGE}?view=orders", "주문 목록")
    opener = "[data-pp-as-open]"
    tab.click(opener, name="줄에서 AS 창 열기", ms=1200)
    tab.click(CLOSE, name="창 닫기")
    tab.click(opener, name="다시 열기", ms=1200)
    tab.key("Escape", "글쇠로 닫기")


RUNS = [
    Run("a2", "pc", tabs), Run("a2", "phone", tabs), Run("a2", "pc", from_list), Run("a2", "pc", info), Run("a2", "phone", info), Run("a2", "pc", push),
    Run("a2", "pc", drawing), Run("a2", "pc", files), Run("a2", "pc", items), Run("a2", "phone", delete), Run("a2", "pc", intake), Run("a2", "phone", intake_again),
]
