"""주문 고치기에서 하는 일들. 주문 고치기의 옛 코드를 지울 때 함께 지운다.

    python -X utf8 tools/qa/same_actions.py order_edit --data orders …      부르는 법은 same_actions.py 맨 위

칸을 고치면 저절로 저장되므로, 고치는 일은 저마다 다른 주문에서 한다.
"""
from __future__ import annotations

from tools.qa.behave.tab import Look, Run, Tab
from tools.qa.page_text import Screen

#: 스크립트에 넘길 값을 템플릿이 글자로 적지 않고 속성으로 두면서 새로 생긴 것과, 속성에서 스크립트로 옮긴 것.
HANDED_OVER = ("data-default-orderer", "data-factory2-label", "data-my-role", "data-spec-picker-enabled", "data-payment-toggle", "onerror",
               "data-blueprint-drop", "data-blueprint-view", "data-blueprint-delete", "ondragover", "ondragleave", "ondrop",
               *(f"data-pay-icon-{kind}-{state}" for kind in ("deposit", "balance") for state in ("confirmed", "unconfirmed")))
ROOT, WINDOW, CALENDAR = "#erpEditShell", ".modal.show", ".flatpickr-calendar.open"
#: 화면이 뜬 뒤 느긋하게 받는 목록. 앞 장면에 잡힐 때도, 뒷장면에 잡힐 때도 있어 차례를 견주지 않는다.
LATE_LISTS = ("/api/wdcalculator/products", "/api/wdcalculator/spec-field-presets", "/api/wdcalculator/additional-options/categories")
LOOK = Look(page="/edit/31", quiet=("notif", "/api/notices", "favicon", "pending-", "/api/erp-actions/badge", *LATE_LISTS), rest=900, screen=Screen(
    whole=(ROOT, WINDOW, CALENDAR), texts=(ROOT, WINDOW, CALENDAR, ".toast.show", ".alert"), history=True, styled=True,
    unseen=("class", "style", "hidden", "onclick", "onchange", *HANDED_OVER), storage="foms:erp-add-autosave"))
SAVE = "#erp-save-btn"
FIELD_URL, SAVE_URL = "**/api/update_order_field", "**/api/orders/*/structured"
#: 저절로 저장하고 답을 받기까지 넉넉한 시간.
LONG = 3500
#: 제품 목록은 옆 칸이 가장 길었던 때의 높이로 굳는다. 첨부가 먼저 오느냐에 따라 달라지니 다 뜬 뒤 다시 재게 한다.
MEASURE_AGAIN = """() => {
    const rail = document.querySelector('.item-rail');
    if (!rail) return;
    rail.style.minHeight = '';
    window.ErpItemsMasterDetail?.syncRailHeight();
}"""


def opened(tab: Tab, path: str, name: str = "처음") -> None:
    """주문 화면을 열고, 다 뜬 뒤의 높이로 적는다."""
    tab.page.goto(tab.base + path, wait_until="load")
    snap_when_still(tab, name)


def reopened(tab: Tab) -> None:
    """새로고침하고, 다 뜬 뒤의 높이로 적는다."""
    tab.page.reload(wait_until="load")
    snap_when_still(tab, "새로고침")


def snap_when_still(tab: Tab, name: str) -> None:
    tab.page.wait_for_timeout(1300)
    tab.page.evaluate(MEASURE_AGAIN)
    tab.snap(name, 300)


def write(tab: Tab, target: str, text: str, ms: int = LONG) -> None:
    """칸을 지우고 적은 뒤 칸을 떠난다. 저절로 저장되기를 기다렸다 적는다."""
    box = tab.visible(target).first
    box.fill(text)
    box.press("Tab")
    tab.snap(f"적음 {target} {text!r}", ms)


def tabs(tab: Tab) -> None:
    """탭 넷을 옮겨 다니고 계산기를 나란히 편다."""
    opened(tab, "/edit/31")
    for one in ("#calculator-tab", "#erp-estimate-tab", "#change-history-tab", "#erp-order-tab"):
        tab.click(one, ms=2500)
    if not tab.visible("#erpWdcSplitToggle").count():
        return
    tab.click("#erpWdcSplitToggle", name="계산기 같이 보기", ms=2500)
    tab.click("#erpWdcSplitToggle", name="계산기 닫기", ms=1500)


def switches(tab: Tab) -> None:
    """펴고 접는 칸과 직접 적기로 바꾸는 네모."""
    opened(tab, "/edit/2")
    for part in ("phone", "measure", "construction"):
        tab.click(f'[data-bs-target="#erp-collapse-{part}-note"]', name=f"특이사항 펴기 {part}")
    for box in ("#erp-orderer-direct", "#erp-orderer-direct", "#erp-manual-phone-input", "#erp-urgent-flag", "#erp-self-measurement"):
        tab.click(box, ms=LONG)
    tab.pick("#erp-measurement-time-select", 4, "실측 시간 직접 적기", LONG)
    tab.pick("#erp-construction-time-select", 1, "시공 시간 오전", LONG)


def calendars(tab: Tab) -> None:
    """실측일과 시공일 달력을 열고 하루를 고른다."""
    opened(tab, "/edit/3")
    for which in ("measurement", "construction"):
        tab.click(f"#erp-{which}-date-open", name=f"달력 열기 {which}", ms=1500)
        tab.click(f"{CALENDAR} .flatpickr-day:not(.flatpickr-disabled):not(.prevMonthDay)", 21, "하루 고르기", LONG)
        tab.key("Escape", "달력 닫기")


def typing(tab: Tab) -> None:
    """고객 · 비고 · 담당자를 고친다."""
    opened(tab, "/edit/4")
    write(tab, "#erp-customer-name", "김철수")
    write(tab, "#erp-customer-phone", "01000000009")
    write(tab, "#erp-notes", "벨을 누르지 마세요 <b>")
    write(tab, "#erp-address", "서울 어딘가 77")
    tab.visible("#erp-manager-entry").first.fill("이영희")
    tab.key("Enter", "담당자 더하기", LONG, on="#erp-manager-entry")
    tab.click(".foms-name-chips__remove", name="담당자 빼기", ms=LONG)
    reopened(tab)


def items(tab: Tab) -> None:
    """제품을 더하고 고치고 지운다."""
    opened(tab, "/edit/5")
    tab.click("#erp-md-rail-add-item", name="제품 더하기", ms=LONG)
    tab.click(".foms-product-item__expand", name="더한 제품 펼치기")
    write(tab, '[data-erp="product_name"]', "신발장")
    write(tab, '[data-erp="spec_width"]', "1200")
    tab.click("[class*=erp-add-spec-row]", name="규격 줄 더하기", ms=LONG)
    write(tab, '[data-erp="price"]', "1500000")
    write(tab, '[data-erp="color"]', "흰색\n둘째 줄")
    tab.click("#erp-md-btn-prev", name="앞 제품")
    tab.click("#erp-md-btn-next", name="다음 제품")
    tab.click("#erp-md-rail-summary-btn", name="전체 항목 요약", ms=1500)
    tab.key("Escape", "요약 닫기", 1200)
    tab.page.locator("#erp-md-rail-search").fill("신발")
    tab.snap("제품 찾기", 900)
    tab.page.locator("#erp-md-rail-search").fill("")
    tab.click(".erp-remove-item-btn", name="제품 지우기", ms=LONG)


def money(tab: Tab) -> None:
    """예약금 · 자유 입력 · 입금 확인 · 저장."""
    opened(tab, "/edit/14")
    write(tab, "#erp-deposit-amount", "300000")
    write(tab, "#erp-free-input-text", "추가 운반")
    write(tab, "#erp-free-input-amount", "50000")
    write(tab, "#erp-cash-receipt", "010-0000-0000")
    tab.click(".erp-payment-confirm-btn", name="입금 확인", ms=LONG)
    tab.click(".erp-payment-confirm-btn", 1, "잔금 확인", LONG)
    tab.click(SAVE, name="저장", ms=5000)


def words(tab: Tab) -> None:
    """주문 글로 바꾸고 베낀다. 손님께 보낸 자취를 본다."""
    opened(tab, "/edit/6")
    tab.click("#erp-gen-text-btn", name="변환", ms=1500)
    tab.click("#erp-copy-text-btn", name="복사", ms=1500)
    tab.click("[data-erp-alimtalk-trace-open]", name="보낸 자취", ms=2000)
    tab.key("Escape", "자취 닫기", 1200)
    for one in ("drawing-btn", "btn", "measure-btn", "as-btn"):
        tab.answer("**/api/**push**", 200, '{"success": false, "error": "보내지 못함"}')
        tab.click(f"#erp-channeltalk-push-{one}", name=f"채널톡 {one}", ms=2000)
        tab.key("Escape", "그만두기", 1200)


def windows(tab: Tab) -> None:
    """단계 바꾸기 창과 AS 접수 창을 열고 닫는다."""
    opened(tab, "/edit/8")
    tab.pick("#erp-workflow-stage", 2, "단계를 바로 고름", 2500)
    tab.key("Escape", "단계 창 닫기", 1500)
    tab.click("[data-erp-stage-override-open]", name="강제로 바꾸기", ms=2000)
    tab.key("Escape", "강제 창 닫기", 1500)
    tab.click("[data-erp-as-receive-open]", name="AS 접수", ms=2000)
    tab.key("Escape", "AS 창 닫기", 1500)


def refused(tab: Tab) -> None:
    """저장이 막혔을 때: 고장 · 화면 글 · 끊김 · 먼저 바뀜."""
    for status, body in ((500, '{"success": false, "error": "저장하지 못함"}'), (200, "<html>"), (0, ""),
                         (409, '{"success": false, "error": "먼저 바뀜", "code": "CONFLICT"}')):
        opened(tab, "/edit/7", f"답이 {status or '끊김'}")
        for url in (FIELD_URL, SAVE_URL):
            tab.answer(url, status, body)
        write(tab, "#erp-notes", f"막힌 글 {status}")
        tab.click(SAVE, name="저장", ms=4000)
        for url in (FIELD_URL, SAVE_URL):
            tab.real_answer(url)


def plain(tab: Tab) -> None:
    """예전 주문서: 옵션 적는 법 · 실측시간 · 지방 주문."""
    opened(tab, "/edit/25")
    tab.pick("#option_type", "online", "온라인 글로")
    tab.pick("#option_type", "direct", "칸마다 직접")
    tab.pick("#measurement_time_select", 1, "실측시간 고르기")
    tab.click("#clear_direct_options_btn", name="적은 옵션 지우기")
    tab.click("#restore_direct_options_btn", name="되돌리기")
    tab.click("#is_regional", name="지방 주문")
    tab.click(".regional-checkbox", name="지방 주문 한 단계")


def phone_sheet(tab: Tab) -> None:
    """휴대폰 주문서: 접힌 칸을 펴고 적는다."""
    opened(tab, "/edit/4")
    for part in ("schedule", "attachments", "order", "received"):
        tab.click(f"#erp-mobile-collapse-{part}-toggle", name=f"접힌 칸 {part}", ms=1500)
    write(tab, "#erp-customer-name", "김철수")
    write(tab, "#erp-customer-phone", "01000000009")
    write(tab, "#erp-address", "서울 어딘가 77")
    tab.click("#erp-address-search-btn", name="주소 찾기", ms=2000)
    reopened(tab)


def phone_items(tab: Tab) -> None:
    """휴대폰 주문서: 제품을 더하고 고치고 지운다."""
    opened(tab, "/edit/5")
    tab.click("#erp-add-item-btn", name="제품 더하기", ms=LONG)
    write(tab, '[data-erp="product_name"]', "신발장")
    write(tab, '[data-erp="spec_width"]', "1200")
    tab.click("[class*=erp-add-spec-row]", name="규격 줄 더하기", ms=LONG)
    write(tab, '[data-erp="price"]', "1500000")
    tab.click(".erp-fp-view", name="날짜 고르기 열기", ms=1500)
    tab.key("Escape", "날짜 고르기 닫기")
    tab.click(".erp-remove-item-btn", name="제품 지우기", ms=LONG)


def phone_money(tab: Tab) -> None:
    """휴대폰 주문서: 예약금 · 잔금 받는 법 · 입금 확인 · 저장."""
    opened(tab, "/edit/14")
    write(tab, "#erp-deposit-amount", "300000")
    tab.click('[data-balance-method="카드"]', name="잔금은 카드로", ms=LONG)
    tab.click('[data-balance-method="custom"]', name="잔금 받는 법 직접 적기", ms=LONG)
    tab.click(".erp-payment-confirm-btn", name="예약금 확인", ms=LONG)
    tab.click(SAVE, name="저장", ms=5000)


def phone_send(tab: Tab) -> None:
    """휴대폰 주문서: 보내기 고르는 창을 열고 닫는다."""
    opened(tab, "/edit/6")
    for button in ("channeltalk-push-picker", "alimtalk-picker"):
        tab.click(f"#erp-{button}-btn", name=f"창 열기 {button}", ms=2000)
        tab.key("Escape", "창 닫기", 1500)


RUNS = [
    *(Run("admin", "pc", do) for do in (tabs, switches, calendars, typing, items, money, words, windows, refused, plain)),
    *(Run("admin", "phone", do) for do in (tabs, phone_sheet, phone_items, phone_money, phone_send)),
    Run("admin", "tablet", items), Run("sales", "pc", typing), Run("sales", "pc", windows), Run("accounting", "pc", money)]
