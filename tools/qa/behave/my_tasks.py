"""'내 할 일'. PC 의 서랍과 휴대폰의 단추를 펴고, 줄마다 달린 창을 열고, 고객컨펌을 끝까지 적는다.

옛 화면과 새 화면이 같은 파일(`templates/my_tasks/shell.html`)을 넣는다. 새 화면의 도면 창과 함께 있어도 한 번만 저장하는지 여기서 본다.
스위치 `FOMS_MY_TASKS` 를 켜야 보인다.
"""
from __future__ import annotations

from tools.qa.behave.drawing_detail_desk import STEADY, UNSEEN
from tools.qa.behave.tab import Look, Run, Tab
from tools.qa.page_text import Screen

HOME = "/erp/dashboard"
LOOK = Look(page=HOME, screen=Screen(
    whole=("#mytask-root", ".mytask-fab", ".mytask-sheet", ".dwrd-drawer", ".modal.show", "dialog[open]", ".offcanvas.show"),
    unseen=UNSEEN, styled=True, history=True), quiet=("favicon", "/api/notices", "notif"), rest=900)
#: 도면 알림 창은 서랍을 가리므로 숨긴다. 깜박이는 것은 세워 둔다.
STILL = """addEventListener('DOMContentLoaded', () => { const s = new CSSStyleSheet();
  s.replaceSync('#foms-drawing-alert { display: none !important; } .spinner-border, .mytask-fab { animation: none !important; }');
  document.adoptedStyleSheets = [...document.adoptedStyleSheets, s]; });"""


def _open(tab: Tab, path: str) -> None:
    tab.context.add_init_script(STEADY.replace("SEED", "7"))
    tab.page.add_init_script(STILL)
    tab.go(path)


def _close(tab: Tab) -> None:
    tab.key("Escape", name="Esc", ms=900)
    if tab.visible("[data-mytask-dialog]").count():
        tab.click("[data-mytask-dialog] [data-bs-dismiss=modal]", name="닫기", ms=1200)


def _acts(tab: Tab, most: int = 14) -> None:
    """할 일 단추를 종류마다 둘까지 눌러 창을 열었다 닫는다. 실측 완료는 창 없이 바로 저장하므로 누르지 않는다."""
    acts = tab.visible("[data-mytask-act]")
    count = acts.count()
    tab.note("할 수 있는 일", [f'{acts.nth(nth).get_attribute("data-mytask-act")}:{acts.nth(nth).get_attribute("data-mytask-id")}' for nth in range(count)])
    seen: list[str] = []
    for nth in range(min(count, 60)):
        act = tab.visible("[data-mytask-act]").nth(nth).get_attribute("data-mytask-act") or ""
        if seen.count(act) >= 2 or len(seen) >= most or act == "measured":
            continue
        seen.append(act)
        tab.click("[data-mytask-act]", nth, name=f"{act} 창", ms=2500)
        _close(tab)


def desk(tab: Tab) -> None:
    _open(tab, HOME)
    tab.click('[data-mytask-desk="handle"]', name="서랍 펴기", ms=2000)
    for nth in range(tab.visible("[data-mytask-fold]").count()):
        tab.click("[data-mytask-fold]", nth, name=f"펼침 {nth}")
    _acts(tab)
    tab.click('[data-mytask-desk="sched"]', name="내 일정", ms=1500)
    tab.click('[data-mytask-desk="close"]', name="닫기")


def phone(tab: Tab) -> None:
    _open(tab, HOME)
    tab.click(".mytask-fab", name="단추", ms=2000)
    for nth in range(min(8, tab.visible("[data-mytask-toggle]").count())):
        tab.click("[data-mytask-toggle]", nth, name=f"펼침 {nth}")
    _acts(tab)
    tab.click('[data-mytask-tab="schedule"]', name="내 일정", ms=1500)
    tab.click(".mytask-sheet [data-mytask-close].foms-tower__sheet-icon", name="닫기")


def _confirm(tab: Tab) -> None:
    if tab.visible('[data-mytask-act="confirm"]').count():
        tab.click('[data-mytask-act="confirm"]', name="고객컨펌 창", ms=2500)


def confirm_here(tab: Tab) -> None:
    """목록에서 고객컨펌 창을 열어 끝낸다."""
    _open(tab, HOME)
    tab.click('[data-mytask-desk="handle"]', name="서랍 펴기", ms=2000)
    _confirm(tab)
    tab.click("[data-mytask-dialog] [data-ok-submit]", name="고객컨펌 완료", ms=5000)


def then_detail(tab: Tab) -> None:
    """목록에서 창을 한 번 연 탭으로 도면 상세에 가서 고객컨펌을 끝낸다."""
    _open(tab, HOME)
    tab.click('[data-mytask-desk="handle"]', name="서랍 펴기", ms=2000)
    _confirm(tab)
    _close(tab)
    tab.page.evaluate("to => window.FOMS_ERP_SHELL.navigateByShell(to)", "/erp/drawing-workbench/34")
    tab.snap("도면 상세 34", 5000)
    tab.note("묶인 표시", tab.page.evaluate("() => Object.keys(window).filter(k => /CUSTOMER_(OK|SEND)_BOUND/.test(k)).sort()"))
    tab.click('[data-bs-target="#dwCustomerOkModal"]', name="고객컨펌 창", ms=1500)
    tab.click("#dwCustomerOkModal [data-ok-submit]", name="고객컨펌 완료", ms=5000)


def in_detail(tab: Tab) -> None:
    """도면 상세 화면 위에서 목록을 펴 고객컨펌을 끝낸다."""
    _open(tab, "/erp/drawing-workbench/34")
    tab.click('[data-mytask-desk="handle"]', name="서랍 펴기", ms=2000)
    _confirm(tab)
    tab.click("[data-mytask-dialog] [data-ok-submit]", name="고객컨펌 완료", ms=5000)


RUNS = [
    *(Run("sales", "pc", act) for act in (desk, confirm_here, then_detail, in_detail)),
    Run("sales", "phone", phone),
    Run("admin", "pc", desk),
    Run("admin", "phone", phone),
]
