"""내 수수료 화면과 정산 화면의 수수료 탭에서 하는 일들. 영업 수수료의 옛 코드를 지울 때 함께 지운다.

    python -X utf8 tools/qa/same_actions.py commission --data commission …      부르는 법은 same_actions.py 맨 위
"""
from __future__ import annotations

from tools.qa.behave.tab import Look, Run, Tab
from tools.qa.page_text import Screen

MINE, TAB, SETTINGS = "/erp/my-commission", "/erp/settlement?tab=commission", "/admin/sales-freelancers"
LOOK = Look(page=MINE, screen=Screen(
    whole=(".foms-mc-page", "#foms-settle-cm-root", "#global-image-viewer.d-flex", ".foms-sf"),
    texts=(".foms-mc-page", "#foms-settle-cm-root", ".foms-sf"), history=True, styled=True))
ROW, DRAWING = ".foms-mc__sum", ".foms-mc__item[open] [data-foms-mc-drawing]"
CHOOSE, MONTH = "[data-settlement-cm-user]", "[data-settlement-cm-month]"
AMOUNT, REASON = "[data-settlement-cm-ded-amount]", "[data-settlement-cm-ded-reason]"


def set_month(tab: Tab, month: str) -> None:
    """수수료 탭의 달을 바꾼다. 브라우저의 달 고르기 창은 눌러 볼 수 없어 값이 바뀐 신호를 직접 준다."""
    tab.page.locator(MONTH).first.evaluate(
        "(box, month) => { box.value = month; box.dispatchEvent(new Event('change', {bubbles: true})); }", month)
    tab.snap(f"{month} 달", 1100)


def type_in(tab: Tab, order: int, field: str, value: str) -> None:
    """한 주문의 칸에 값을 적고 엔터를 친다."""
    target = f'[data-settlement-cm-row="{order}"] [data-settlement-cm-input="{field}"]'
    box = tab.visible(target)
    if not box.count():
        tab.click(target)  # 칸이 없으면 못 누른 것으로 남는다.
        return
    box.first.fill(value)
    box.first.press("Enter")
    tab.snap(f"{order} {field}={value!r}", 1100)


def answer_prompt(tab: Tab, text: str) -> None:
    """까닭을 묻는 창에 `text` 를 적은 것으로 한다."""
    tab.page.evaluate("text => { window.prompt = () => text; }", text)


def mine_rows(tab: Tab) -> None:
    """줄을 모두 펼쳐 보고 기준과 달을 바꾼다."""
    tab.go(MINE)
    tab.click_each(ROW, 20)
    tab.click(".foms-mc__basis-btn", 1, "실측 기준", 1300)
    tab.click(ROW, 1)
    for _ in range(3):
        tab.click(".foms-mc__step", 0, "이전 달", 1300)
    tab.back()
    tab.click('[aria-label="다음 달"]', 0, "다음 달", 1300)
    tab.reload()


def mine_drawings(tab: Tab) -> None:
    """도면을 크게 열어 넘기고 닫는다."""
    tab.go(f"{MINE}?month=2026-11")
    tab.click(f".foms-mc__item:has([data-foms-mc-drawing]) {ROW}", 0, "도면이 있는 줄")
    tab.click(DRAWING, 0, "첫 도면")
    tab.key("ArrowRight", "다음 도면")
    tab.key("Escape", "도면 닫기")
    tab.click(DRAWING, 1, "둘째 도면")
    tab.click("#global-viewer-close", 0, "닫기 단추")


def mine_closed(tab: Tab) -> None:
    """지난 지급에서 마감한 달을 열고, 주문 번호로도 연다."""
    tab.go(MINE)
    tab.click(".foms-mc__recent-month", 0, "지난 지급 첫 줄", 1300)
    tab.click_each(ROW, 12)
    tab.click(".foms-mc__recent-month", 1, "지난 지급 둘째 줄", 1300)
    tab.go(f"{MINE}?order=22", "주문 번호로 열기")
    tab.click(".foms-mc__item:has(.foms-mc__ded) .foms-mc__sum", 0, "차감이 있는 줄")


def mine_proxy(tab: Tab) -> None:
    """회계가 프리랜서 두 사람의 화면을 대신 본다."""
    for person in (9, 13):
        tab.go(f"{MINE}?user_id={person}", f"{person} 대신 보기")
        tab.click(ROW, 0, "첫 줄")
        tab.click(".foms-mc__basis-btn", 1, "실측 기준", 1300)
        tab.click(".foms-mc__step", 0, "이전 달", 1300)


def tab_look(tab: Tab) -> None:
    """사람 · 달 · 기준을 바꾸고 비슷한 이름과 마감 기록을 펼친다."""
    tab.go(TAB)
    tab.click("[data-settlement-cm-near] summary", 0, "비슷한 이름")
    tab.click('[data-settlement-cm-basis="measurement"]', 0, "실측 기준", 1100)
    tab.click('[data-settlement-cm-basis="completion"]', 0, "완료 기준", 1100)
    for month in ("2026-12", "2026-10", "2026-11"):
        set_month(tab, month)
    tab.click_each("[data-settlement-cm-closing-detail]", 3)
    tab.pick(CHOOSE, "13", "둘째 프리랜서")
    tab.pick(CHOOSE, "9", "첫 프리랜서")


def tab_edit(tab: Tab) -> None:
    """시공비와 요율을 고친다. 숫자가 아닌 값, 음수, 다른 창이 먼저 고친 칸도 본다."""
    tab.go(TAB)
    type_in(tab, 21, "install_cost", "280000")
    type_in(tab, 21, "install_cost", "가나다")
    type_in(tab, 20, "rate_override_bp", "4.25")
    type_in(tab, 20, "rate_override_bp", "400")
    type_in(tab, 24, "install_cost", "-5000")
    type_in(tab, 21, "install_cost", "")
    tab.answer("**/api/sales-commission/inputs/**", 409, '{"success": false, "data": null, "error": "다른 사람이 먼저 고쳤어요."}')
    type_in(tab, 23, "install_cost", "111111")


def tab_deduct(tab: Tab) -> None:
    """차감 창에서 빈 채로 넣어 보고, 한 건을 넣었다가 취소한다."""
    tab.go(TAB)
    tab.click('[data-settlement-cm-row="14"] [data-settlement-cm-ded]', 0, "차감 창", 900)
    tab.click("[data-settlement-cm-ded-add]", 0, "빈 채로 넣기", 900)
    for box, text in ((AMOUNT, "15000"), (REASON, "시험 차감")):
        tab.visible(box).first.fill(text)
    tab.click("[data-settlement-cm-ded-add]", 0, "넣기", 1300)
    tab.click('[data-settlement-cm-row="14"] [data-settlement-cm-ded]', 0, "차감 창 다시", 900)
    answer_prompt(tab, "잘못 넣음")
    tab.click("[data-settlement-cm-ded-void]", 0, "차감 취소", 1300)
    tab.click('[data-settlement-cm-row="22"] [data-settlement-cm-ded]', 0, "차감이 있던 줄", 900)
    tab.click("[data-settlement-cm-ded-close]", 0, "창 닫기")


def tab_peek(tab: Tab) -> None:
    """도면을 보면서 요율을 적는 판을 넘긴다."""
    tab.go(TAB)
    tab.click('[data-settlement-cm-row="24"] [data-settlement-cm-peek-open]', 0, "도면이 있는 줄", 900)
    tab.click("[data-settlement-cm-peek-sheet]", 1, "둘째 도면")
    for way in ("prev", "next", "big"):
        tab.click(f"[data-settlement-cm-peek-{way}]", 0, way, 900)
    tab.key("Escape", "닫기")
    tab.click("[data-settlement-cm-peek-close]", 0, "판 닫기")


def tab_close(tab: Tab) -> None:
    """11월을 마감하고 지급 완료로 바꾼다. 둘째 프리랜서는 마감했다가 취소한다."""
    tab.go(TAB)
    tab.click("[data-settlement-cm-close-open]", 0, "마감 창", 1100)
    tab.click("[data-settlement-cm-close-cancel]", 0, "그만두기")
    tab.click("[data-settlement-cm-close-open]", 0, "마감 창 다시", 1100)
    tab.click("[data-settlement-cm-close-confirm]", 0, "마감하기", 1500)
    tab.click("[data-settlement-cm-closing-paid]", 0, "지급 완료", 1500)
    tab.pick(CHOOSE, "13", "둘째 프리랜서")
    tab.click("[data-settlement-cm-close-open]", 0, "둘째 마감 창", 1100)
    tab.click("[data-settlement-cm-close-confirm]", 0, "둘째 마감하기", 1500)
    answer_prompt(tab, "")
    tab.click("[data-settlement-cm-closing-cancel]", 0, "까닭 없이 취소", 1300)
    answer_prompt(tab, "시공비를 다시 확인합니다")
    tab.click("[data-settlement-cm-closing-cancel]", 0, "마감 취소", 1500)


def fill(tab: Tab, form: str, **values: str) -> None:
    """설정 화면의 칸에 값을 적는다. 고르는 칸이면 그 값을 고른다."""
    for name, value in values.items():
        box = tab.page.locator(f'{form} [name="{name}"]').first
        if box.evaluate("node => node.tagName") == "SELECT":
            box.select_option(value)
        else:
            box.fill(value)


def settings_look(tab: Tab) -> None:
    """프리랜서 두 사람의 요율 이력을 본다."""
    tab.go(SETTINGS)
    for order in range(2):  # 단추 색이 다 바뀐 뒤에 찍는다. 바뀌는 도중이면 같은 화면도 색이 달라 보인다.
        tab.click("[data-sf-list] .btn-link", order, f"{order}번째 사람", 900)


def settings_edit(tab: Tab) -> None:
    """빈 채로 저장해 보고, 한 사람을 새로 넣고, 고치고, 요율을 바꾼다. 다른 창이 먼저 고친 답도 본다."""
    form, rate = "[data-sf-form]", "[data-sf-rate-form]"
    save, save_rate = f'{form} [type="submit"]', f'{rate} [type="submit"]'
    tab.go(SETTINGS)
    tab.click(save, 0, "빈 채로 저장", 900)
    fill(tab, form, user_id="5", match_name="시험영업", start_month="2026-11", tax_type="NONE", lahom="3.255")
    tab.click(save, 0, "요율이 틀림", 900)
    fill(tab, form, lahom="3.25", haud="0", personal="100")
    tab.click(save, 0, "새로 넣기", 1300)
    tab.click(save_rate, 0, "달 없이 요율 바꾸기", 900)
    fill(tab, rate, effective_month="2027-01", lahom="4", haud="가", personal="6")
    tab.click(save_rate, 0, "숫자가 아닌 요율", 900)
    fill(tab, rate, haud="5.5")
    tab.click(save_rate, 0, "요율 바꾸기", 1300)
    tab.click("[data-sf-list] .btn-outline-secondary", 0, "고치기", 900)
    tab.click("[data-sf-cancel]", 0, "새로 추가로", 900)
    tab.click("[data-sf-list] .btn-outline-secondary", 1, "다른 사람 고치기", 900)
    tab.click(f'{form} [name="active"]', 0, "끄기")
    tab.click(save, 0, "고친 것 저장", 1300)
    tab.answer("**/api/admin/sales-freelancers", 409, '{"success": false, "data": null, "error": "그사이 다른 사람이 고쳤어요."}')
    tab.click("[data-sf-list] .btn-outline-secondary", 0, "고치기 다시", 900)
    tab.click(save, 0, "먼저 고친 사람이 있음", 1300)


RUNS = [
    *(Run("freelancer", size, act) for size in ("phone", "pc") for act in (mine_rows, mine_drawings, mine_closed)),
    Run("accounting", "pc", mine_proxy),
    *(Run("accounting", "pc", act) for act in (tab_look, tab_edit, tab_deduct, tab_peek, tab_close)),
    *(Run("accounting", size, settings_look) for size in ("pc", "phone")),
    # 한 사람을 새로 넣는 장면이라 같은 DB 에서 두 번 하지 못한다.
    Run("admin", "pc", settings_edit),
]
