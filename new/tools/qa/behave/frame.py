"""공용 틀에서 하는 일들: 메뉴 펼치기 · 보기 설정 바꾸기 · 셸로 옮겨 다니기. 공용 틀의 옛 코드를 지울 때 함께 지운다.

    python -X utf8 tools/qa/same_actions.py frame --data board …      부르는 법은 same_actions.py 맨 위
"""
from __future__ import annotations

from tools.qa.behave.tab import Look, Run, Tab
from tools.qa.page_text import Screen

HOME = "/erp/dashboard"
MEASURE = "/erp/measurement"
SHIP = "/erp/shipment"
TEXT_SIZE_PAGE = "/admin"
#: 나눈 화면 왼쪽 줄은 PC 와 휴대폰 폭에서 그려지지 않아 뺀다. 모양은 same_styles 가 그 폭에서 견준다.
LOOK = Look(page=HOME, screen=Screen(
    whole=("header", "nav:not(.foms-split-side-tab)", ".offcanvas", ".toast", ".foms-tablet-rail", ".erp-mobile-shell-header"), texts=("main",),
    unseen=("class", "style", "onclick", "data-foms-mine-only"), styled=True, history=True, storage="foms|erp"), quiet=("favicon",))
#: 화면을 덮는 확인창은 알림 구역 것이라 가리고, 도는 표시는 찍을 때마다 각도가 달라 멈춘다.
STILL = """addEventListener('DOMContentLoaded', () => {
  const still = new CSSStyleSheet();
  still.replaceSync('#foms-drawing-alert { display: none !important; } .spinner-border { animation: none !important; }');
  document.adoptedStyleSheets = [...document.adoptedStyleSheets, still];
});"""
MENU = '.erp-mobile-shell-header [data-bs-toggle="offcanvas"]'


def home(tab: Tab) -> None:
    """현황판을 연다."""
    tab.page.add_init_script(STILL)
    tab.go(HOME)


def hop(tab: Tab, to: str, name: str) -> None:
    """셸로 화면을 옮기고 적는다."""
    tab.page.wait_for_function("() => window.FOMS_ERP_SHELL && window.FOMS_ERP_SHELL.navigateByShell", timeout=60_000)
    tab.page.evaluate("to => { window.FOMS_ERP_SHELL.navigateByShell(to); }", to)
    tab.page.wait_for_function("to => location.pathname === to", arg=to, timeout=60_000)
    tab.snap(name, 2500)
    tab.note("새 문서를 열지 않음", tab.page.evaluate("window.__same === 1"))


def user_menu(tab: Tab) -> None:
    """내 메뉴를 자판과 바깥 누르기로 여닫는다."""
    home(tab)
    tab.click("#userDropdown", name="펼침")
    tab.key("Escape", name="Esc")
    tab.click("#userDropdown", name="다시 펼침")
    tab.click("main", name="바깥 누름")


def mine_only(tab: Tab) -> None:
    """'내 것만'은 켠 채로 새로 고쳐도 남는다."""
    home(tab)
    tab.click("#global-mine-only-btn", name="켬", ms=5000)
    tab.reload()
    tab.click("#global-mine-only-btn", name="끔", ms=5000)
    tab.click("#global-notification-btn", name="알림", ms=1500)


def phone_menu(tab: Tab) -> None:
    """메뉴 서랍을 여닫고, 서랍에서 다른 화면으로 간다."""
    home(tab)
    tab.click(MENU, name="서랍", ms=1000)
    tab.click("#erp-mobile-menu-drawer .btn-close", name="닫음", ms=1000)
    tab.click('.erp-mobile-bottom-nav [data-bs-toggle="offcanvas"]', name="더보기", ms=1000)
    tab.key("Escape", name="Esc", ms=1000)
    tab.click(MENU, name="다시 서랍", ms=1000)
    tab.click("#erp-mobile-menu-drawer .erp-mobile-menu-drawer__link", name="서랍에서 이동", ms=3000)


def text_size(tab: Tab) -> None:
    """글자 크기는 새로 고쳐도 남고, 가운데를 누르면 처음으로 돌아간다."""
    home(tab)
    for step in ("1", "1", "-1"):
        tab.click(f'[data-foms-fs-step="{step}"]:visible', name=f"글자 {step}")
    tab.reload()
    tab.click("[data-foms-fs-reset]:visible", name="처음 크기")


def screen_size(tab: Tab) -> None:
    """화면 크기도 남는다. 창 너비를 바꿔도 메뉴가 깨지지 않는다."""
    home(tab)
    tab.click("#userDropdown", name="펼침")
    tab.click('[data-foms-ui-zoom-step="1"]:visible', name="화면 크게")
    tab.reload()
    tab.click("#userDropdown", name="펼침")
    tab.click("[data-foms-ui-zoom-reset]:visible", name="처음 크기")
    tab.resize(1000, 900, "좁은 창")
    tab.resize(1500, 1000, "넓은 창")


def phone_text_size(tab: Tab) -> None:
    """휴대폰에서는 화면마다 글자 크기를 따로 둔다."""
    tab.page.add_init_script(STILL)
    tab.go(TEXT_SIZE_PAGE)
    tab.click('[data-foms-fs-step="1"]:visible', name="글자 크게")
    tab.reload()
    home(tab)


def travel(tab: Tab) -> None:
    """셸은 본문만 바꾼다. 두 바퀴를 돌아도 듣는 일이 겹치지 않고, 앞뒤로 가기가 맞는다."""
    home(tab)
    tab.page.evaluate("window.__same = 1")
    for n in range(2):
        hop(tab, MEASURE, f"실측 {n}")
        hop(tab, SHIP, f"출고 {n}")
        hop(tab, HOME, f"현황판 {n}")
    tab.back(ms=3000)
    tab.forward(ms=3000)


def phone_travel(tab: Tab) -> None:
    """아래 줄을 눌러 옮겨 다닌다."""
    home(tab)
    tab.page.evaluate("window.__same = 1")
    hop(tab, MEASURE, "실측")
    tab.click('.erp-mobile-bottom-nav a[data-foms-nav-id="dashboard"]', name="아래 줄 현황판", ms=3000)
    tab.back(ms=3000)


def refused(tab: Tab) -> None:
    """옮겨 갈 화면을 서버가 못 주면 어떻게 하는지."""
    home(tab)
    tab.answer("**/erp/measurement*", 500, "<h1>오류</h1>", "text/html")
    tab.click('a[data-foms-nav-id="measurement"]:visible, a[href="/erp/measurement"]:visible', name="실측이 막힘", ms=3000)
    tab.real_answer("**/erp/measurement*")
    tab.go(HOME, "돌아옴")


RUNS = [
    Run("admin", "pc", user_menu), Run("admin", "pc", mine_only), Run("sales", "phone", phone_menu),
    Run("admin", "pc", text_size), Run("admin", "pc", screen_size), Run("admin", "phone", phone_text_size),
    Run("admin", "pc", travel), Run("admin", "tablet", travel), Run("admin", "phone", phone_travel), Run("admin", "pc", refused)]
