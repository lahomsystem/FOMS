"""새 주문 넣기에서 하는 일들. 새 주문의 옛 코드를 지울 때 함께 지운다.

    python -X utf8 tools/qa/same_actions.py order_new --data orders …      부르는 법은 same_actions.py 맨 위

PC 는 한 장짜리(기존 주문 · ERP 주문 두 탭), 휴대폰은 네 단계 마법사다.
"""
from __future__ import annotations

from tools.qa.behave.partner_steps import STEADY_RANDOM
from tools.qa.behave.order_edit import HANDED_OVER
from tools.qa.behave.tab import Look, Run, Tab
from tools.qa.page_text import Screen

ROOT = ("#pane-legacy", "#erp-order", "#foms-wizard-root", ".modal.show", ".offcanvas.show", ".flatpickr-calendar.open")
#: 숨은 탭의 글을 읽으면 브라우저가 본문에 든 스타일 글까지 함께 주므로, 글은 보이는 탭에서만 읽는다(요소는 숨은 것도 견준다).
SHOWN = ("#pane-legacy.active", "#erp-order.active", *ROOT[2:])
LOOK = Look(page="/add?key=qa-empty", quiet=("notif", "/api/notices", "favicon", "pending-", "/api/erp-actions/badge"), rest=900,
            screen=Screen(whole=ROOT, texts=(*SHOWN, ".toast.show", ".alert"), history=True, styled=True,
                          unseen=("class", "style", "hidden", "onclick", "onchange", *HANDED_OVER), storage="foms:erp-add-autosave"))
NEXT, PREV, RECOVER = "#foms-wizard-next", "#foms-wizard-prev", "#foms-wizard-recover-btn"
DRAFT_URL, SAVE_URL = "**/api/erp/order-draft*", "**/api/orders/erp/draft/autosave"
#: '자동저장됨' 글은 서서히 사라진다. 사라지는 도중에 재면 투명도가 볼 때마다 다르므로 단숨에 사라지게 한다.
NO_FADE = """addEventListener('DOMContentLoaded', () => { const css = document.createElement('style');
css.textContent = '#foms-wizard-autosave { transition: none !important; }'; document.head.append(css); });"""
#: 저절로 저장하고 답을 받기까지 넉넉한 시간.
LONG = 3500


def start(tab: Tab, path: str, name: str = "처음") -> None:
    """무작위 번호를 늘 같게 한 뒤 연다. 초안 번호가 열 때마다 달라 견줄 수 없기 때문이다."""
    tab.page.add_init_script(STEADY_RANDOM)
    tab.page.add_init_script(NO_FADE)
    tab.go(path, name)


def write(tab: Tab, target: str, text: str, ms: int = LONG) -> None:
    """칸을 지우고 적은 뒤 칸을 떠난다. 저절로 저장되기를 기다렸다 적는다."""
    box = tab.visible(target).first
    box.fill(text)
    box.press("Tab")
    tab.snap(f"적음 {target} {text!r}", ms)


def old_form(tab: Tab) -> None:
    """기존 주문 탭: 옵션 적는 법 · 전화 직접 적기 · 지방 주문 · 빈 채 보내기 · 등록."""
    start(tab, "/add")
    tab.pick("#option_type", "direct", "칸마다 직접")
    tab.pick("#option_type", "online", "온라인 글로")
    tab.pick("#measurement_time_select", 1, "실측시간 고르기")
    for box in ("#manual_phone_input", "#is_regional", "#is_self_measurement", "#is_cabinet"):
        tab.click(box)
    write(tab, "#payment_amount", "1500000", 700)
    tab.click('#pane-legacy [type="submit"]', name="빈 채 등록", ms=1500)
    for target, text in (("#customer_name", "홍길동"), ("#phone", "010-0000-0008"), ("#address", "서울 어딘가 8"), ("#product", "붙박이장")):
        write(tab, target, text, 300)
    tab.click('#pane-legacy [type="submit"]', name="등록", ms=LONG)


def sheet(tab: Tab) -> None:
    """ERP 주문 탭: 빈 채 저장 · 저절로 저장 · 제품 더하기 · 돈 · 저장."""
    start(tab, "/add")
    tab.click("#erp-order-tab", name="ERP 주문 탭", ms=2000)
    tab.click("#erp-save-btn", name="빈 채 저장", ms=2500)
    write(tab, "#erp-customer-name", "홍길동")
    write(tab, "#erp-customer-phone", "01000000008")
    write(tab, "#erp-address", "서울 어딘가 8")
    tab.click("#erp-md-rail-add-item", name="제품 더하기", ms=LONG)
    write(tab, '[data-erp="product_name"]', "신발장")
    write(tab, '[data-erp="price"]', "900000")
    write(tab, "#erp-deposit-amount", "100000")
    tab.click("#erp-gen-text-btn", name="변환", ms=1500)
    tab.click("#erp-save-btn", name="저장", ms=6000)


def come_back(tab: Tab) -> None:
    """적다 만 주문: 새로고침하고 되살린다. 서버가 못 받을 때도 본다."""
    start(tab, "/add")
    tab.click("#erp-order-tab", name="ERP 주문 탭", ms=2000)
    tab.answer(SAVE_URL, 0, "")
    write(tab, "#erp-customer-name", "김철수")
    tab.real_answer(SAVE_URL)
    tab.reload()
    tab.click("#erp-order-tab", name="다시 ERP 주문 탭", ms=2500)


def steps(tab: Tab) -> None:
    """마법사: 이어 쓰기를 누르고 네 단계를 오간다."""
    start(tab, "/add?key=qa-full")
    tab.click("[data-wizard-help]", name="도움말", ms=1500)
    tab.key("Escape", "도움말 닫기", 1200)
    tab.click(RECOVER, name="이어 쓰기", ms=1500)
    for stage in (2, 3, 4):
        tab.click(NEXT, name=f"{stage}단계로", ms=LONG)
    tab.click('[data-wizard-goto="2"]', name="제품 고치러 가기", ms=2000)
    tab.click(PREV, name="앞 단계", ms=2000)


def blanks(tab: Tab) -> None:
    """마법사: 빈 채 다음 · 하나씩 채우기 · 없는 답."""
    start(tab, "/add?key=qa-empty")
    tab.click(NEXT, name="빈 채 다음", ms=2000)
    write(tab, "#wiz-customer-name", "홍길동")
    write(tab, "#wiz-phone", "01000000008")
    write(tab, "#wiz-address", "서울 어딘가 8")
    # 고른 뒤 1초에 저절로 저장된다. 그 저장이 끝난 뒤에 답을 막아야 어느 저장이 막혔는지가 늘 같다.
    tab.pick("#wiz-orderer-mode", 1, "발주사 고르기", ms=LONG)
    for status, body in ((500, '{"success": false, "error": "저장하지 못함"}'), (0, "")):
        tab.answer(DRAFT_URL, status, body)
        tab.click(NEXT, name=f"답이 {status or '끊김'} 일 때 다음", ms=LONG)
        tab.real_answer(DRAFT_URL)
        tab.click(PREV, name="앞 단계", ms=2000)


def products(tab: Tab) -> None:
    """마법사 둘째 단계: 제품을 접고 펴고 더하고 적는다."""
    start(tab, "/add?key=qa-full")
    tab.click(RECOVER, name="이어 쓰기", ms=1500)
    tab.click(NEXT, name="둘째 단계로", ms=LONG)
    tab.click("[data-foms-product-toggle]", name="제품 접기")
    tab.click("[data-foms-product-toggle]", name="제품 펴기")
    write(tab, '[data-product-field="spec_width"]', "1200+600")
    tab.click("[data-spec-add]", name="규격 줄 더하기", ms=1500)
    write(tab, '[data-product-field="price"]', "1200000")
    tab.click("#foms-wizard-add-product", name="제품 더하기", ms=1500)
    write(tab, "#wiz-deposit-amount", "300000")


def plans(tab: Tab) -> None:
    """마법사 셋째 단계: 날짜 · 담당 · 표시 · 비고."""
    start(tab, "/add?key=qa-regional")
    tab.click(RECOVER, name="이어 쓰기", ms=1500)
    for stage in (2, 3):
        tab.click(NEXT, name=f"{stage}단계로", ms=LONG)
    write(tab, "#wiz-construction-date", "2026-12-28")
    tab.pick("#wiz-construction-time-mode", 3, "시공 시간", 1500)
    tab.pick("#wiz-sales-manager", 1, "영업 담당", 1500)
    for flag in ("regional", "factory2", "urgent"):
        tab.click(f'label[for="wiz-flag-{flag}"]', name=f"표시 {flag}", ms=1500)
    write(tab, "#wiz-notes", "벨을 누르지 마세요 <b>")


def sending(tab: Tab) -> None:
    """마법사 마지막 단계: 알림톡 창을 그만두고, 다시 열어 보내고, 등록한다.

    준비물 서버는 바깥으로 못 보낸다. 보낸 것으로 치려면 `FOMS_FIXTURE_SENDS=ok` 를 앞에 붙여 부른다.
    """
    start(tab, "/add?key=qa-submit")
    tab.click(RECOVER, name="이어 쓰기", ms=1500)
    for stage in (2, 3, 4):
        tab.click(NEXT, name=f"{stage}단계로", ms=LONG)
    tab.click("#foms-wizard-alimtalk-btn", name="알림톡", ms=LONG)
    tab.click("#foms-wizard-send-cancel", name="그만두기", ms=1200)
    tab.click("#foms-wizard-alimtalk-btn", name="다시 알림톡", ms=LONG)
    tab.click("#foms-wizard-send-confirm", name="보내기", ms=4000)
    if tab.page.locator("#foms-wizard-send-cancel").is_visible():
        tab.click("#foms-wizard-send-cancel", name="못 보낸 창 그만두기", ms=1200)
    tab.click(NEXT, name="등록 창", ms=2500)
    tab.click("#foms-wizard-send-confirm", name="등록하고 보내기", ms=6000)


RUNS = [
    *(Run("admin", "pc", do) for do in (old_form, sheet, come_back)), Run("sales", "pc", sheet), Run("admin", "tablet", steps),
    *(Run("admin", "phone", do) for do in (steps, blanks, products, plans, sending))]
