"""지방 · 자가실측 주문판에서 하는 일들. 이 화면의 옛 코드를 지울 때 함께 지운다.

    python -X utf8 tools/qa/same_actions.py regional --data regional …      부르는 법은 same_actions.py 맨 위

공유 창에서는 보내는 단추를 누르지 않는다.
"""
from __future__ import annotations

from tools.qa.behave.tab import Look, Run, Tab
from tools.qa.page_text import Screen

PAGE = "/regional_dashboard"
SELF = "/self_measurement_dashboard"
LOOK = Look(page=PAGE, screen=Screen(
    whole=(".regional-dashboard", ".self-measurement-dashboard", "#status-toast"), texts=("body",),
    unseen=("class", "style", "hidden", "onclick", "data-regional-filter", "data-choice", "data-regional-fold", "data-regional-blueprint",
            "data-search-query", "data-today", "data-factory2-label"),
    styled=True, history=True), rest=900)
SECTIONS = ("#section-shipping", "#section-pending", "#section-scheduled", "#section-completed")
STILL = """addEventListener('DOMContentLoaded', () => {
  const still = new CSSStyleSheet();
  still.replaceSync(':is(#a#b#c, *) { animation: none !important; }');
  document.adoptedStyleSheets = [...document.adoptedStyleSheets, still];
});"""
RELOADED = 2600
TOGGLE = "button:has(#toggle-text)"


def _open(tab: Tab, path: str, name: str = "처음") -> None:
    """상차 알림의 깜빡임을 멈추고 연다. 멈추지 않으면 적는 때마다 흐리기가 다르다."""
    tab.page.add_init_script(STILL)
    tab.go(path, name)


def _press_all(tab: Tab, section: str, words: tuple[str, ...]) -> None:
    for word in words:
        tab.click(f'{section} button:has-text("{word}")')


def _write(tab: Tab, target: str, value: str) -> None:
    """칸에 적고 다른 곳으로 나간다."""
    tab.visible(target).first.fill(value)
    tab.key("Tab", f"{target} 에 적고 나감", RELOADED)


def filters(tab: Tab) -> None:
    """시공 구분 · 실측 단추로 거르고, 완료 목록을 펴고 접는다."""
    _open(tab, PAGE)
    for section in SECTIONS[:3]:
        _press_all(tab, section, ("하우드", "협력사", "전체"))
    _press_all(tab, "#section-pending", ("실측완료", "실측대기", "실측전체"))
    tab.click(TOGGLE)
    _press_all(tab, "#section-completed", ("하우드", "협력사"))
    tab.click(TOGGLE)


def jumps(tab: Tab) -> None:
    """바로가기 줄로 옮겨 다닌다."""
    _open(tab, PAGE)
    tab.click_each("#regional-jumpbar a", 5, 900)


def search(tab: Tab) -> None:
    """찾고, 다른 화면에 갔다 온다."""
    _open(tab, PAGE)
    for word in ("시험손님상차", "없는 손님", ""):
        tab.page.locator('input[name="search_query"]').first.fill(word)
        tab.key("Enter", f"찾기 {word!r}", 1500, on='input[name="search_query"]')
    _open(tab, SELF, "자가실측")
    tab.back()
    _press_all(tab, "#section-pending", ("하우드",))


def checks(tab: Tab) -> None:
    """체크 칸을 켜고 끈다. 다시 열어 저장된 것을 본다."""
    _open(tab, PAGE)
    for section in SECTIONS[:3]:
        for nth in (0, 3, 3):
            tab.click(f"{section} input[type=checkbox]", nth, ms=RELOADED)
    tab.reload()


def dates(tab: Tab) -> None:
    """날짜 칸을 고치고 비운다."""
    _open(tab, PAGE)
    for section in ("#section-pending", "#section-scheduled", "#section-shipping"):
        _write(tab, f"{section} input.editable-date", "2026-12-22")
    _write(tab, "#section-pending input.editable-date", "")
    tab.reload()


def memos(tab: Tab) -> None:
    """메모를 적는다. 자가실측은 메모를 펴고 접는 단추도 누른다."""
    _open(tab, PAGE)
    _write(tab, "textarea", "문 앞에 두기 <b>")
    tab.reload()
    _open(tab, SELF)
    tab.click(".memo-toggle-btn")
    _write(tab, "textarea", "문 앞에 두기 <b>")
    tab.click(".memo-toggle-btn")
    tab.reload()


def drawings(tab: Tab) -> None:
    """도면 단추로 큰 그림을 열고 닫는다."""
    for path in (PAGE, SELF):
        _open(tab, path)
        tab.click('button[title="도면 보기"]', ms=1500)
        tab.key("Escape", "닫는다")


def share(tab: Tab) -> None:
    """공유 창을 열고 닫는다."""
    _open(tab, PAGE)
    for nth in range(2):
        tab.click(".js-regional-share-open", nth, ms=1500)
        tab.key("Escape", "창을 닫는다")


def self_board(tab: Tab) -> None:
    """자가실측: 상태를 고르고, 단계를 켜고, 날짜를 적고, 완료 목록을 편다."""
    _open(tab, SELF)
    tab.click("input[type=checkbox]", ms=RELOADED)
    _write(tab, "input.editable-date", "2026-12-23")
    tab.click(TOGGLE)
    tab.click(TOGGLE)
    tab.pick(".status-dropdown", 2, ms=1500)
    tab.reload()


def refused(tab: Tab) -> None:
    """서버가 거절하거나 끊기면 칸이 되돌아간다."""
    for path, status, body in ((PAGE, 200, '{"success": false, "message": "<b>안 됩니다</b>"}'), (PAGE, 500, "{}"), (SELF, 0, "")):
        _open(tab, path)
        for pattern in ("**/api/update_*", "**/api/*regional*"):
            tab.answer(pattern, status, body)
        tab.click("input[type=checkbox]", ms=RELOADED)
        _write(tab, "input.editable-date", "2026-12-24")
        for pattern in ("**/api/update_*", "**/api/*regional*"):
            tab.real_answer(pattern)


def phone_cards(tab: Tab) -> None:
    """폰에서는 줄이 카드다. 눌러 펴고 접는다."""
    _open(tab, PAGE)
    tab.click_each("table.regional-mcards > tbody > tr", 4, 500)
    tab.click("table.regional-mcards > tbody > tr")
    tab.click("#regional-jumpbar a", 2)


def phone_checks(tab: Tab) -> None:
    """폰: 카드를 펴고 체크 칸을 켜고 끈다. 저장하면 화면이 새로 읽혀 카드가 접히므로 그때마다 다시 편다."""
    _open(tab, PAGE)
    for section in SECTIONS[:3]:
        for nth in (0, 0):
            tab.click(f"{section} table.regional-mcards > tbody > tr", ms=500)
            tab.click(f"{section} table.regional-mcards > tbody > tr input[type=checkbox]", nth, ms=RELOADED)
    tab.reload()


ACTS = (filters, jumps, search, checks, dates, memos, drawings, share, self_board, refused)
RUNS = [
    *(Run("admin", "pc", act) for act in ACTS),
    *(Run("admin", "phone", act) for act in (phone_cards, filters, phone_checks, self_board)),
    *(Run("viewer", "pc", act) for act in (checks, memos)),
]
