"""견적 계산기를 눌러 보는 묶음. 옛 계산기를 지울 때 함께 지운다.

`tools/qa/fixtures/estimate.py` 자료와 함께 쓴다. 저장하고 지운 것이 다음 묶음에 남으므로, 같은 견적을 건드리는 묶음은 표에서 따로 돌린다.
견적 번호를 만드는 무작위 수는 차례가 정해진 수로 바꾼다. 저장한 뒤에는 '저장 완료' 표시가 걷힐 때까지 기다렸다가 적는다.
"""
from __future__ import annotations

from tools.qa.area_profiles import profile_of
from tools.qa.before_after import clean
from tools.qa.behave.partner_steps import QUIET, settle, steady_random, write
from tools.qa.behave.tab import Look, Run, Tab

LOOK = Look("/wdcalculator", profile_of("estimate").screen(), quiet=QUIET, rest=600)

SAVED_MS = 4200
ROW, OPTION, NOTE = ".base-component-row", ".additional-option-item", ".note-item"
CATEGORY, MANY = ".wd-cat-panel.is-open", ".wd-madd-panel.is-open"
CARD, SAVED = "#estimatesListContainer .card[data-estimate-id]", "#savedEstimatesList .saved-estimate-row"
#: 알림 상자는 열고 5초 뒤에 저절로 걷힌다. 걷히는 순간과 적는 순간이 겹치지 않게 그 뒤에 누르기 시작한다.
ALERTS_GONE_MS = 5500
#: 도는 그림은 적는 순간마다 각도가 다르고, 위에 칸이 끼어들 때 브라우저가 굴림을 맞추는 순간도 그때그때 달라 둘 다 멈춘다.
STILL_PAGE = """document.addEventListener('DOMContentLoaded', () => {
    const still = document.createElement('style');
    still.textContent = '.spinner-border { animation: none !important; } * { overflow-anchor: none !important; }';
    document.head.append(still);
});"""
#: 부드러운 굴림 둘이 겹치면 멈추는 자리가 그때그때 다르다. 어디로 굴리는지만 보려고 바로 옮긴다.
STILL_SCROLL = """(() => {
    const go = Element.prototype.scrollIntoView;
    Element.prototype.scrollIntoView = function (how) {
        return go.call(this, how && how.behavior ? { ...how, behavior: 'instant' } : how);
    };
})();"""


#: 옛 화면은 이 속성의 따옴표를 두 번 바꿔 적어 두었다. 화면이 다 읽은 뒤에 한 번 푼 글로 맞춰, 담긴 값이 같은지만 견준다.
ONE_QUOTE = """
  window.addEventListener('load', () => setTimeout(() => {
    for (const name of ['data-categories', 'data-notes-categories']) {
      for (const box of document.querySelectorAll(`[${name}*="&quot;"]`)) {
        box.setAttribute(name, box.getAttribute(name).replaceAll('&quot;', '"'));
      }
    }
  }));
"""
#: 옛 화면에만 있고 늘 숨어 있어 누를 수도 볼 수도 없는 '더 보기'와 '접기' 자리. 새 화면에는 만들지 않아 견줄 때 양쪽에서 치운다.
NEVER_SHOWN = """
  new MutationObserver(() => {
    for (const box of document.querySelectorAll('#savedEstimatesMoreWrap, #savedEstimatesCollapseBar')) {
      if (box.offsetParent) throw new Error(`${box.id} 이(가) 보입니다`);
      box.remove();
    }
  }).observe(document, { childList: true, subtree: true });
"""


def ready(tab: Tab) -> None:
    """돌릴 때마다 달라지는 것(무작위 수, 도는 그림, 부드러운 굴림)을 잡아 둔다. 새 탭을 열 때마다 부른다."""
    steady_random(tab)
    for script in (STILL_PAGE, STILL_SCROLL, NEVER_SHOWN, ONE_QUOTE):
        tab.page.add_init_script(script)


def start(tab: Tab, path: str = "/wdcalculator") -> None:
    """계산기를 열고 자료까지 다 받은 뒤에 적는다."""
    ready(tab)
    tab.page.goto(tab.base + path, wait_until="load")
    settle(tab)
    tab.snap("처음", 1300)
    tab.page.wait_for_timeout(ALERTS_GONE_MS)


def pick_from(tab: Tab, opener: str, group: str, item: str, nth: int = 0) -> None:
    """분류가 접힌 고르기 창에서 분류를 펼치고 하나를 고른다."""
    tab.click(opener, nth, name="고르기 창")
    tab.press(f'{CATEGORY} .wd-cat-group__head:has-text("{group}")')
    tab.click(f'{CATEGORY} .wd-cat-group.is-open .wd-cat-opt:has-text("{item}")', name=f"{item} 고르기")


def product(tab: Tab, group: str, item: str, width: str, row: int = 0) -> None:
    """구성 한 줄에 제품을 고르고 가로를 적는다."""
    pick_from(tab, f"{ROW} .wd-cat-trigger", group, item, row)
    write(tab, f"{ROW} .base-width-input", width, row)
    tab.snap(f"가로 {width}")


def add_many(tab: Tab, opener: str, *items: str) -> None:
    """여러 개를 한꺼번에 더하는 창에서 이름으로 찾아 고른다. 둘째부터는 찾는 말을 바꿔도 앞에서 고른 것이 남는지 본다."""
    tab.click(opener, name="여러 개 더하기 창")
    for item in items:
        write(tab, f"{MANY} .wd-madd-search-input", item)
        tab.click(f"{MANY} .wd-madd-opt", name=f"{item} 고르기")
    tab.click(f"{MANY} .wd-madd-btn--primary", name="고른 것 더하기")


def save(tab: Tab, button: str = "#saveEstimateBtn", name: str = "저장") -> None:
    tab.click(button, name=name, ms=SAVED_MS)


def refuse_next(tab: Tab) -> None:
    """다음에 뜨는 물음 하나에만 '취소'라고 답한다."""
    def refuse(dialog: object) -> None:
        tab._sent.append(f"취소 {dialog.type} {dialog.message}")
        dialog.dismiss()
        tab.page.on("dialog", tab._accept_dialog)

    tab.page.remove_listener("dialog", tab._accept_dialog)
    tab.page.once("dialog", refuse)


def new_estimate(tab: Tab) -> None:
    """제품과 가로 → 옵션 둘 → 쿠폰 → 비고 → 저장."""
    start(tab)
    first_estimate(tab)


def first_estimate(tab: Tab) -> None:
    tab.click("#saveEstimateBtn", name="빈 채로 저장")
    write(tab, "#customerName", "새 손님")
    product(tab, "붙박이장", "몰딩(푸쉬)", "2841")
    add_many(tab, "#addOptionBtn", "TYPE01", "폭 301")
    write(tab, f"{OPTION} [data-option-quantity]", "3")
    tab.snap("옵션 셋으로")
    write(tab, "#globalCouponValue", "50000")
    tab.snap("쿠폰")
    write(tab, "#shippingCost", "80000")
    tab.click("#shippingIncluded", name="운임 포함 끄기")
    pick_from(tab, f"{NOTE} .wd-cat-trigger", "최소 주문", "여닫이 5자")
    tab.click("#addEstimateBtn", name="견적 추가")
    save(tab)


def embedded(tab: Tab) -> None:
    """주문 화면 안에 넣어 쓰는 꼴."""
    start(tab, "/wdcalculator?embedded=1&order_id=3&customer_name=%ED%99%8D%EA%B8%B8%EB%8F%99")
    first_estimate(tab)
    tab.click("#wdEmbeddedSavedToggle", name="저장된 견적 열기")
    tab.click("#wdEmbeddedSavedClose", name="저장된 견적 닫기")
    tab.click("#wdEmbeddedSavedToggle", name="다시 열기")
    tab.key("Escape")


def six_estimates(tab: Tab) -> None:
    """견적 여섯 개를 더하고 가운데를 지우고 고치고 이름을 바꾸고 복사한다."""
    start(tab)
    write(tab, "#customerName", "여섯 손님")
    for number, width in enumerate(("1000", "1499", "2400", "2401", "300.5", "2*1200"), 1):
        product(tab, "붙박이장" if number % 2 else "슬라이딩", "몰딩(푸쉬)" if number % 2 else "슬라이딩", width)
        tab.click("#addEstimateBtn", name=f"견적 {number} 더하기")
    refuse_next(tab)
    tab.click(f"{CARD} .delete-estimate-btn", 2, name="지우기 취소")
    tab.click(f"{CARD} .delete-estimate-btn", 2, name="가운데 지우기")
    tab.click(f"{CARD} .edit-estimate-btn", 1, name="고치기", ms=1300)
    write(tab, f"{ROW} .base-width-input", "3000")
    tab.click("#addEstimateBtn", name="고친 것 적용", ms=1300)
    tab.click(f"{CARD} .edit-estimate-name-btn", name="이름 고치기 창")
    write(tab, ".estimate-display-name-input", "바꾼 <b>이름</b>")
    tab.click(".estimate-display-name-save-btn", name="이름 저장")
    tab.click(f"{CARD} .edit-estimate-name-btn", 1, name="이름 고치기 창 둘째")
    tab.click(".estimate-display-name-cancel-btn", name="이름 고치기 취소")
    tab.click(f"{CARD} .copy-estimate-btn", 1, name="복사")
    save(tab)


def find_and_fix(tab: Tab) -> None:
    """저장 견적을 찾아 불러오고 고쳐 다시 저장한다. 옛 모양도 불러오고 목록에서 지운다."""
    start(tab)
    for words in ("1,625,000", "홍길동", "없는 손님"):
        write(tab, "#sidebarSearchInput", words)
        tab.click("#sidebarSearchBtn", name=f"찾기 {words}")
    write(tab, "#sidebarSearchInput", "")
    tab.key("Enter", "모두 찾기", on="#sidebarSearchInput")
    load(tab, 2)
    tab.click(f"{CARD} .edit-estimate-btn", name="첫 견적 고치기", ms=1300)
    write(tab, f"{OPTION} [data-option-price]", "123,456")
    tab.click("#addEstimateBtn", name="고친 것 적용")
    save(tab, name="다시 저장")
    for number in (8, 9, 11, 6, 5):
        load(tab, number)
        tab.click(f"{CARD} .edit-estimate-btn", name=f"견적 {number} 고치기", ms=1300)
    refuse_next(tab)
    tab.click(f'{SAVED}[data-estimate-id="10"] .delete-estimate-btn', name="목록에서 지우기 취소")
    tab.click(f'{SAVED}[data-estimate-id="10"] .delete-estimate-btn', name="목록에서 지우기", ms=1300)
    tab.click("#refreshEstimatesBtn", name="목록 새로 받기")
    tab.click("#resetEstimateBtn", name="새 견적 작성", ms=2500)


def load(tab: Tab, number: int) -> None:
    tab.click(f'{SAVED}[data-estimate-id="{number}"] .load-estimate-btn', name=f"견적 {number} 불러오기", ms=1500)


def link_orders(tab: Tab) -> None:
    """주문이 하나 · 둘 · 없는 손님을 차례로 잇는다. 이미 이은 것은 거절된다."""
    start(tab)
    for number, name in ((3, "주문 하나"), (3, "이미 이은 것"), (5, "주문 없음"), (2, "주문 둘")):
        tab.click(f'{SAVED}[data-estimate-id="{number}"] .match-order-btn', name=f"잇기 {name}", ms=1500)
    tab.click("#orderSelectionModal .select-order-btn", name="주문 고르기", ms=1500)


def by_hand(tab: Tab) -> None:
    """직접 단가 · 직접 적는 줄 · 줄 더하고 빼기 · 고르는 창을 닫는 길."""
    start(tab)
    tab.pick(f"{ROW} .base-mode-select", "manual", "커스텀으로")
    for box, words in ((".base-manual-name", "직접 만든 장"), (".base-manual-price30", "90000"), (".base-width-input", "2999")):
        write(tab, f"{ROW} {box}", words)
    tab.snap("30cm 단가")
    tab.pick(f"{ROW} .base-manual-pricing-type", "1m", "1m 단가로")
    write(tab, f"{ROW} .base-manual-price1m", "333333")
    tab.snap("1m 단가")
    tab.click("#addBaseComponentBtn", name="구성 줄 더하기")
    tab.pick(f"{ROW} .base-mode-select >> nth=1", "direct", "직접으로")
    tab.click(f"{ROW} .base-add-fee-btn", name="추가금 줄 더하기")
    write(tab, f"{ROW} .base-additional-fee-name", "도장비")
    write(tab, f"{ROW} .base-additional-fee-amount", "70000")
    tab.snap("추가금")
    tab.click(f"{ROW} .base-remove-fee-btn", name="추가금 줄 빼기")
    tab.click(f"{ROW} .base-remove-btn", 1, name="구성 줄 빼기")
    tab.click("#addOptionBtn", name="옵션 창")
    tab.click(f"{MANY} .wd-madd-group__head", name="옵션 묶음 펼치기")
    tab.click(f"{MANY} .wd-madd-panel__close", name="옵션 창 닫기")
    tab.click("#addOptionBtn", name="옵션 창 다시")
    tab.click(f"{MANY} .wd-madd-btn--ghost", name="옵션 직접 적는 줄")
    write(tab, f"{OPTION} [data-option-name]", "직접 적은 옵션")
    write(tab, f"{OPTION} [data-option-price]", "15500")
    tab.snap("직접 적은 옵션")
    tab.click(f"{OPTION} [data-toggle-direct-input]", name="옵션 고르기로 바꿈")
    tab.click(f"{OPTION} .remove-option-btn", name="옵션 빼기")
    add_many(tab, "#btnAddNote", "슬라이딩 8자", "내부 구성")
    tab.click(f"{NOTE} .toggle-note-type", name="비고 직접 적기로")
    write(tab, f"{NOTE} .note-input", "현장에서 다시 잼")
    tab.click(f"{NOTE} .remove-note", 1, name="비고 빼기")
    tab.click("#addEstimateBtn", name="견적 추가")
    tab.click("#wdUnitPriceMetaToggle", name="단가 표시 끄기")
    tab.reload("다시 열어도 꺼진 채")
    tab.click("#wdUnitPriceMetaToggle", name="단가 표시 켜기")


def leaving(tab: Tab) -> None:
    """저장하지 않고 나가려 할 때. 처음에는 남고, 다음에는 나간다."""
    start(tab, "/wdcalculator?estimate_id=1")
    refuse_next(tab)
    tab.click('a.btn:has-text("제품 설정")', name="나가려다 남기", ms=1500)
    tab.click('a.btn:has-text("제품 설정")', name="그대로 나가기", ms=1500)


def by_address(tab: Tab) -> None:
    """주소에 적힌 견적이나 주문으로 연다."""
    start(tab, "/wdcalculator?estimate_id=2")
    for path in ("estimate_id=8", "estimate_id=999", "estimate_id=12&embedded=1", "order_id=1", "order_id=2&customer_name=%EA%B9%80%EC%B2%A0%EC%88%98"):
        tab.new_page(f"/wdcalculator?{path}", ready, ms=1500)
        tab.snap(f"주소 {path}")
    # 주문 고치는 화면은 글칸 높이가 늦게 잡히고 이 구역도 아니어서, 어디로 갔는지만 적는다.
    if tab.press("#backToOrderBtn", ms=1500):
        tab.log.append(f"도착 {clean(tab.page.url, tab.base)}")


def freelancer_list(tab: Tab) -> None:
    """프리랜서는 자기 견적만 보고 연다."""
    start(tab)
    load(tab, 12)
    write(tab, "#sidebarSearchInput", "홍길동")
    tab.click("#sidebarSearchBtn", name="남의 손님 찾기")
    tab.new_page("/wdcalculator?estimate_id=1", ready, ms=1500)
    tab.snap("남의 견적 주소")


RUNS = [
    *(Run("admin", "pc", act) for act in (new_estimate, six_estimates, find_and_fix, link_orders, by_hand, leaving, by_address, embedded)),
    Run("freelancer", "pc", new_estimate), Run("freelancer", "pc", freelancer_list),
    Run("sales", "phone", embedded),
]
