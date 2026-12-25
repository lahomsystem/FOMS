"""눕힌 태블릿의 실측 양식에서 하는 일들. 양식의 옛 코드를 지울 때 함께 지운다.

    python -X utf8 tools/qa/same_actions.py measure_form --data measure …      부르는 법은 same_actions.py 맨 위

채널톡 · 알림톡을 보내는 단추는 누르지 않는다. 그 단추는 tests/frontend/measure_form 이 가짜 서버로 견준다.
"""
from __future__ import annotations

from tools.qa.behave.tab import Look, Run, Tab
from tools.qa.page_text import Screen

PAGE = "/erp/measurement"
LOOK = Look(page=PAGE, screen=Screen(
    whole=(".foms-tablet-measure-split",), texts=("body",),
    unseen=("class", "data-default-orderer", "data-factory2-label", "data-cs-team-short"), styled=True, history=True), rest=900)
CARD = ".foms-tablet-measure-card"
SEARCH = "[data-foms-tablet-measure-search]"
SAVE = "[data-foms-tablet-measure-save]"
#: 고친 뒤 1.5초가 지나면 스스로 저장한다. 저장하고 다시 읽을 때까지 기다린다.
SAVED = 3500
NO_ALERT = """addEventListener('DOMContentLoaded', () => {
  const hide = new CSSStyleSheet();
  hide.replaceSync('#foms-drawing-alert { display: none !important; }');
  document.adoptedStyleSheets = [...document.adoptedStyleSheets, hide];
});"""


def _field(name: str) -> str:
    return f'[data-tmf-field="{name}"]'


def _write(tab: Tab, target: str, value: str, nth: int = 0) -> None:
    """칸에 적고 다른 칸으로 나간다."""
    box = tab.visible(target)
    if box.count() <= nth:
        tab.note("없는 칸", target)
        return
    box.nth(nth).fill(value)
    tab.key("Tab", f"{target} [{nth}] 에 적음", 300)


def _open(tab: Tab) -> None:
    """양식을 가리는 급한 알림 창은 감추고 연다."""
    tab.page.add_init_script(NO_ALERT)
    tab.go(PAGE)
    tab.click(CARD, 1, ms=1500)


def lists(tab: Tab) -> None:
    """손님을 고르고, 갈래로 거르고, 찾는다."""
    tab.go(PAGE)
    tab.click_each(CARD, 6, 1200)
    tab.click_each("[data-measure-bucket]", 4, 400)
    tab.click("[data-measure-bucket]")
    for word in ("오늘", "없는 손님", ""):
        tab.visible(SEARCH).first.fill(word)
        tab.snap(f"찾기 {word!r}", 500)


def tabs(tab: Tab) -> None:
    """주문 · 계산기 · 견적서 탭을 오간다. 탭 안에 다른 화면이 통째로 실리므로 다 실릴 때까지 기다린다."""
    _open(tab)
    for nth in (1, 2, 0):
        tab.click("[data-foms-tmf-tab]", nth, ms=9000)
    tab.click(CARD, 2, ms=1500)


def cards(tab: Tab) -> None:
    """접어 둔 묶음을 편다. 공유 단추는 문자까지 보내므로 누르지 않는다."""
    _open(tab)
    tab.click_each("[data-foms-tmf] summary", 4, 400)


def order_fields(tab: Tab) -> None:
    """주문 칸을 고치면 스스로 저장된다."""
    _open(tab)
    tab.click_each("[data-foms-tmf] summary", 4, 200)
    _write(tab, _field("measurement_date"), "2026-12-18")
    _write(tab, _field("manager"), "홍길동")
    tab.snap("스스로 저장", SAVED)
    for name in ("urgent", "self_measurement", "regional", "orderer_direct"):
        tab.click(_field(name), ms=600)
    _write(tab, _field("urgent_reason"), "이사 날짜가 당겨짐")
    tab.pick(_field("construction_type"), 1)
    tab.click(SAVE, ms=SAVED)
    tab.reload()


def items(tab: Tab) -> None:
    """항목과 치수 줄을 더하고, 적고, 지운다."""
    _open(tab)
    tab.click("[data-tmf-add-item]")
    tab.click("[data-tmf-add-spec-row]")
    for nth, value in enumerate(("1200", "2300", "600")):
        _write(tab, "[data-tmf-spec]", value, nth)
    _write(tab, '[data-tmf-itemfield="price"]', "1234567")
    _write(tab, "[data-tmf-amount]", "100000")
    tab.snap("스스로 저장", SAVED)
    tab.click("[data-tmf-del-spec-row]")
    tab.click("[data-tmf-del-item]")
    tab.click(SAVE, ms=SAVED)
    tab.click(CARD, 2, ms=1500)
    tab.click(CARD, 1, ms=1500)


def conversion(tab: Tab) -> None:
    """보낼 글을 만들고 베낀다."""
    for nth in (1, 3, 4):
        tab.go(PAGE)
        tab.click(CARD, nth, ms=1500)
        tab.click("[data-tmf-gen-text]", ms=1500)
        tab.click("[data-tmf-copy-text]")


def save_and_done(tab: Tab) -> None:
    """임시 저장 · 글쇠로 저장 · 실측 완료."""
    _open(tab)
    _write(tab, _field("manager"), "김철수")
    tab.click("[data-foms-tmf-draft]", ms=SAVED)
    _write(tab, _field("manager"), "이영희")
    tab.key("Control+s", "Ctrl+S 로 저장", SAVED)
    tab.click("[data-foms-tablet-measure-complete]", ms=SAVED)
    tab.reload()


def refused(tab: Tab) -> None:
    """남이 먼저 고쳤거나 서버가 고장 났을 때. 적은 글은 그대로 남는다."""
    for status, body in ((409, '{"success": false, "message": "충돌"}'), (500, "{}"), (0, "")):
        _open(tab)
        tab.answer("**/api/orders/*/structured*", status, body)
        _write(tab, _field("manager"), "홍길동")
        tab.click(SAVE, ms=SAVED)
        tab.real_answer("**/api/orders/*/structured*")
        tab.click("[data-tmf-overwrite]" if status == 409 else SAVE, ms=SAVED)


def leave_unsaved(tab: Tab) -> None:
    """고치자마자 다른 손님을 고르거나 다른 화면에 가도 저장된다."""
    _open(tab)
    _write(tab, _field("manager"), "홍길동")
    tab.click(CARD, 2, ms=SAVED)
    _write(tab, _field("manager"), "김철수")
    tab.go("/regional_dashboard", "지방 주문판")
    tab.back(ms=2500)
    _write(tab, _field("manager"), "이영희")
    tab.click(SAVE, name="돌아온 뒤에도 한 번만 저장", ms=SAVED)


ACTS = (lists, tabs, cards, order_fields, items, conversion, save_and_done, refused, leave_unsaved)
RUNS = [
    *(Run("admin", "tablet", act) for act in ACTS),
    Run("viewer", "tablet", cards),
    Run("sales", "tablet", order_fields),
]
