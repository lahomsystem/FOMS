"""시공 화면과 AS 기사 화면에서 함께 쓰는 손놀림. 시공 구역 셋의 옛 코드를 모두 지울 때 함께 지운다."""
from __future__ import annotations

from tools.qa.behave.tab import Look, Tab
from tools.qa.page_text import Screen

PAGE = "/erp/construction/dashboard"
ROOT = ".erp-construction-dashboard"
GATE = ".foms-cgate-sheet"
CANVAS = "[data-foms-cgate-canvas]"
REASON = "[data-foms-reason-sheet]"
#: 화면과 상관없이 제때 도는 요청. 컴퓨터가 바쁘면 차례가 바뀐다.
QUIET = ("/api/notices", "notif", "favicon")
#: 옛 화면은 누를 일과 모양을 속성으로 적고, 새 화면은 클래스와 data-* 로 적는다. 모양은 계산된 값으로 견주고, 누를 일은 눌러서 견준다.
UNSEEN = ("class", "style", "hidden", "onclick", "onchange", "data-cons-filter-submit", "data-attachment-category", "data-attachment-open", "data-attachment-delete")
LOOK = Look(page=PAGE, screen=Screen(whole=(ROOT, GATE, REASON, ".modal.show"), texts=(".toast", ".foms-toast"), unseen=UNSEEN, styled=True, history=True), rest=700, quiet=QUIET)
PNG = bytes.fromhex("89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000d49444154789c6360f8cfc0f01f0005000"
                    "1ff56c7258d0000000049454e44ae426082")


#: 올림 이름표에 붙는 무작위 수를 차례가 정해진 수로 바꾼다. 차례는 화면을 새로 열어도 이어진다.
STEADY_RANDOM = """Math.random = () => {
    const turn = Number(sessionStorage.getItem('qa-random') || 0) + 1;
    sessionStorage.setItem('qa-random', String(turn));
    return (turn * 0.6180339887498949) % 1;
};"""


#: 여는 단추가 없어 한 번도 보이지 않는 알림 칸을 뺀다. 새 화면에는 옮기지 않았다.
NO_DEAD_PANEL = """new MutationObserver(() => document.getElementById('notification-panel')?.remove())
    .observe(document, { childList: true, subtree: true });"""


def without_dead_panel(tab: Tab) -> None:
    tab.page.add_init_script(NO_DEAD_PANEL)


def enter(tab: Tab, page: str = PAGE) -> None:
    """묶음의 첫걸음. 화면을 한 번 열어 기기 쿠키를 심는다. 쿠키가 없는 첫 화면은 휴대폰 · 태블릿에서도 옛 목록이다."""
    tab.page.add_init_script(STEADY_RANDOM)
    without_dead_panel(tab)
    tab.page.goto(tab.base + page, wait_until="load")
    tab.page.wait_for_timeout(2500)
    tab.forget()


def pictures(count: int) -> list[dict[str, object]]:
    """고르는 창에 넣을 사진들."""
    return [{"name": f"시험{n}.png", "mimeType": "image/png", "buffer": PNG} for n in range(1, count + 1)]


def choose(tab: Tab, box: str, count: int, name: str, ms: int = 1500) -> None:
    """파일 고르는 칸에 사진을 바로 넣는다. 칸이 숨어 있어도 된다."""
    found = tab.page.locator(box)
    tab.note("고르는 칸", found.count())
    if found.count():
        found.first.set_input_files(pictures(count))
    tab.snap(name, ms)


def write(tab: Tab, box: str, text: str, name: str) -> None:
    """보이는 글 칸에 적는다."""
    found = tab.visible(box)
    tab.note("적는 칸", found.count())
    if found.count():
        found.first.fill(text)
    tab.snap(name, 300)


def sign(tab: Tab) -> None:
    """서명 칸에 두 줄을 긋는다."""
    canvas = tab.visible(CANVAS)
    tab.note("서명 칸", canvas.count())
    if not canvas.count():
        return
    canvas.first.scroll_into_view_if_needed()
    box = canvas.first.bounding_box()
    mouse = tab.page.mouse
    for top in (0.3, 0.6):
        mouse.move(box["x"] + box["width"] * 0.2, box["y"] + box["height"] * top)
        mouse.down()
        mouse.move(box["x"] + box["width"] * 0.7, box["y"] + box["height"] * (top + 0.1), steps=6)
        mouse.up()
    tab.snap("서명함", 500)


def refuse_posts(tab: Tab, pattern: str, status: int = 500) -> None:
    """저장만 거절한다. `status` 가 0 이면 끊긴다. 읽는 요청은 서버로 보낸다."""
    def answer(route: object) -> None:
        if route.request.method == "GET":
            route.fallback()
        elif status:
            route.fulfill(status=status, content_type="application/json", body='{"success":false,"error":"안 됨","message":"안 됨"}')
        else:
            route.abort()
    tab.page.route(pattern, answer)


def hop(tab: Tab, to: str, root: str, here: bool) -> None:
    """셸로 화면을 옮기고 `root` 가 보일(`here`) 때까지, 또는 없어질 때까지 기다린다."""
    tab.page.wait_for_function("() => window.FOMS_ERP_SHELL && window.FOMS_ERP_SHELL.navigateByShell", timeout=60_000)
    tab.page.evaluate("to => { window.FOMS_ERP_SHELL.navigateByShell(to); }", to)
    tab.page.wait_for_function("([root, here]) => !!document.querySelector(root) === here", arg=[root, here], timeout=60_000)
    tab.page.wait_for_timeout(2000)


def round_trips(tab: Tab, page: str, root: str, away: str) -> None:
    """세 번 나갔다 온다. 앞의 스크립트가 남아 단추 하나에 일이 두 번 되는지는 이어서 누르는 것이 본다."""
    tab.go(page)
    for n in range(3):
        hop(tab, away, root, False)
        tab.forget()
        hop(tab, page, root, True)
        tab.snap(f"돌아옴 {n}", 500)
