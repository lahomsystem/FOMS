"""태블릿과 휴대폰에서 견적 계산기를 눌러 보는 묶음. 옛 계산기를 지울 때 함께 지운다."""
from __future__ import annotations

from tools.qa.behave.estimate import CARD, LOOK as PC_LOOK, MANY, add_many, load, product, save, start
from tools.qa.behave.partner_steps import write
from tools.qa.behave.tab import Run, Tab

LOOK = PC_LOOK
SHEET = ".wdc2-sheetpicker"


def tablet_estimate(tab: Tab) -> None:
    """태블릿 화면에서 새 견적을 만들고, 고치고, 저장 견적을 찾는다."""
    start(tab)
    write(tab, "#customerName", "태블릿 손님")
    tab.click(".wdc2-prodbtn", name="제품 고르는 판")
    tab.click(f'{SHEET}__body button:has-text("몰딩(푸쉬)")', name="제품 고르기")
    write(tab, ".wdc2-win", "2841")
    tab.snap("가로")
    tab.pick(".wdc2-modesel__select", "direct", "직접으로")
    tab.pick(".wdc2-modesel__select", "select", "제품 선택으로")
    tab.click("[data-add=mine]", name="커스텀 줄")
    tab.click(".wdc2-del", 1, name="커스텀 줄 빼기")
    tab.click("[data-add=opt]", name="옵션 창")
    write(tab, f"{MANY} .wd-madd-search-input", "TYPE0")
    tab.press(f"{MANY} .wd-madd-opt", 0)
    tab.press(f"{MANY} .wd-madd-opt", 1)
    tab.click(f"{MANY} .wd-madd-btn--primary", name="옵션 둘 더하기")
    write(tab, "#globalCouponValue", "50000")
    tab.click(".wdc2-optbtn >> nth=-1", name="비고 고르는 판")
    tab.click(f'{SHEET}__body button:has-text("여닫이 5자")', name="비고 고르기")
    for number in (1, 2, 3):
        tab.click("[data-add-estimate]", name=f"진행 견적에 추가 {number}")
        if number < 3:
            tab.press(".wdc2-qcard__act >> nth=0", ms=1300)
    tab.click(".wdc2-qcard__pen", name="이름 고치기 창")
    tab.click(".estimate-display-name-cancel-btn", name="이름 고치기 취소")
    save(tab, "[data-save]")
    tablet_find(tab)


def tablet_find(tab: Tab) -> None:
    tab.click(".wdc2-topbar__search", name="견적 검색 열기")
    write(tab, "#sidebarSearchInput", "홍길동")
    tab.click("#sidebarSearchBtn", name="찾기 홍길동")
    load(tab, 2)
    tab.click(".wdc2-saved-overlay__close", name="견적 검색 닫기")
    tab.click(".wdc2-qcard__act--danger", 2, name="가운데 지우기")
    tab.click(".wdc2-qcard__act >> nth=0", name="첫 견적 고치기", ms=1300)
    tab.click("[data-add-estimate]", name="고친 것 적용")
    save(tab, "[data-save]", "다시 저장")
    tab.click("[data-reset]", name="새 견적", ms=1300)


def tablet_by_hand(tab: Tab) -> None:
    """태블릿에서 구성품에 추가금을 붙이고, 목록에 없는 것을 손으로 적어 넣는다."""
    start(tab)
    tab.click(".wdc2-addfee__btn", name="추가금 줄")
    write(tab, ".wdc2-subfee__nm", "사다리차")
    write(tab, ".wdc2-subfee__amt", "120000")
    tab.snap("추가금 적기")
    tab.click(".wdc2-subfee__x", name="추가금 빼기")
    tab.click(".wdc2-prodbtn", name="제품 고르는 판")
    tab.click(f"{SHEET} .wdc2-psheet__tab", 2, name="직접입력 탭")
    tab.click(f"{SHEET} .wdc2-psheet__tab", 0, name="선택 탭")
    tab.click(f"{SHEET} .wdc2-psheet__tab", 2, name="다시 직접입력 탭")
    write(tab, f"{SHEET} .wdc2-psheet__in", "사다리차 이용")
    write(tab, f"{SHEET} .wdc2-psheet__in", "70000", 1)
    tab.click(f"{SHEET} .wdc2-psheet__addbtn", name="직접 적은 것 더하기")
    tab.click("[data-add=base]", name="구성 줄 더하기")
    tab.click(".wdc2-prodbtn >> nth=-1", name="둘째 줄 고르는 판")
    tab.click(f"{SHEET} .wdc2-psheet__tab", 1, name="CUSTOM 탭")


def tap(tab: Tab, target: str, nth: int = 0, *, name: str) -> None:
    """견적 고치는 칸을 여닫는 단추를 누르고, 맨 위로 올려 적는다.

    칸을 채우는 일과 그 칸으로 굴리는 일이 따로 돌아서 멈추는 자리가 그때그때 갈린다. 옛 코드끼리 견줘도 다르다.
    """
    if tab.press(target, nth, ms=1300):
        tab.page.evaluate("window.scrollTo({ top: 0, behavior: 'instant' })")
        tab.snap(name)


def phone_estimate(tab: Tab) -> None:
    """휴대폰 화면에서 새 견적을 만들어 담고, 카드를 눌러 고친다."""
    start(tab)
    write(tab, "#customerName", "휴대폰 손님")
    for number in (1, 2, 3):
        tap(tab, "[data-wd-new]", name=f"새 견적 {number}")
        tab.press(".wd-bc-summary")
        product(tab, "붙박이장", "몰딩(푸쉬)", f"{number}841")
        if number == 1:
            add_many(tab, "#addOptionBtn", "TYPE01", "폭 301")
            tab.click(".wd-esec--collapsible .wd-esec__head", name="비고 펼치기")
            tab.click(".wd-esheet-settings summary", name="할인 · 배송 펼치기")
            write(tab, "#globalCouponValue", "50000")
        tap(tab, "[data-wd-edone]", name=f"완료 {number}")
    tap(tab, CARD, 1, name="카드 눌러 고치기")
    tap(tab, "[data-wd-eclose]", name="고치지 않고 닫기")
    tap(tab, f"{CARD} .delete-estimate-btn", 1, name="가운데 지우기")
    save(tab, "[data-wd-save]")


def phone_find(tab: Tab) -> None:
    """휴대폰 화면에서 저장 견적을 찾아 불러오고 고쳐 저장한다."""
    start(tab)
    tab.click("[data-wd-saved]", name="저장된 견적 열기")
    tab.click("[data-wd-close]", name="저장된 견적 닫기")
    tab.click("[data-wd-saved]", name="다시 열기")
    write(tab, "#sidebarSearchInput", "홍길동")
    tab.click("#sidebarSearchBtn", name="찾기 홍길동")
    load(tab, 2)
    tap(tab, CARD, name="첫 견적 고치기")
    tap(tab, "[data-wd-edone]", name="고친 것 적용")
    save(tab, "[data-wd-save]", "다시 저장")


RUNS = [Run("sales", "tablet", tablet_estimate), Run("sales", "tablet", tablet_by_hand), Run("sales", "phone", phone_estimate), Run("sales", "phone", phone_find)]
