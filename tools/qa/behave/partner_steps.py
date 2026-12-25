"""협력사 구역 셋의 눌러 보는 묶음이 함께 쓰는 걸음. 세 구역의 옛 코드를 모두 지울 때 함께 지운다."""
from __future__ import annotations

from tools.qa.behave.tab import MISSED, Tab

#: 화면과 상관없이 제때 도는 요청. 다른 일로 컴퓨터가 바쁘면 차례가 바뀐다.
QUIET = ("/api/notices", "notif", "favicon", "view=nav-fragment")
#: 화면 밖(문서 맨 끝)에 붙는 고르기 창들.
PICKERS = (".wd-madd-panel.is-open", ".wd-cat-panel.is-open", ".ppp")
OPTION_BOX = ".wd-madd-panel.is-open"
SETTLE_LIMIT_MS = 8000

#: 화면이 뽑는 무작위 수를 차례가 정해진 수로 바꾼다. 차례는 화면을 새로 열어도 이어진다(같은 수가 두 번 나오면 두 번 보낸 것으로 친다).
STEADY_RANDOM = """Math.random = () => {
    const turn = Number(sessionStorage.getItem('qa-random') || 0) + 1;
    sessionStorage.setItem('qa-random', String(turn));
    return (turn * 0.6180339887498949) % 1;
};"""


def steady_random(tab: Tab) -> None:
    """한 번만 보내려고 붙이는 이름표가 옛것과 새것에서 같게 나오게 한다. 묶음 맨 앞에서 부른다."""
    tab.page.add_init_script(STEADY_RANDOM)


def settle(tab: Tab) -> None:
    """요청이 잦아들 때까지 기다린다. 끝내 잦아들지 않으면 그대로 간다."""
    from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

    try:
        tab.page.wait_for_load_state("networkidle", timeout=SETTLE_LIMIT_MS)
    except PlaywrightTimeoutError:
        return


def visit(tab: Tab, path: str, name: str) -> None:
    """주소를 열고, 자료까지 다 받은 뒤에 적는다."""
    tab.page.goto(tab.base + path, wait_until="load")
    settle(tab)
    tab.snap(name, 900)


def move(tab: Tab, target: str, name: str, nth: int = 0, merge: str | None = None) -> None:
    """누르면 다른 화면으로 가는 것을 누르고, 그 화면이 다 열린 뒤에 적는다. `merge` 는 `Tab.snap` 과 같다."""
    if tab.press(target, nth, ms=500):
        settle(tab)
        tab.snap(name, 900, merge)


def back(tab: Tab) -> None:
    """뒤로 가고, 화면이 다 열린 뒤에 맨 위로 올려 적는다.

    목록을 나중에 채우는 화면이라 브라우저가 되돌려 놓는 자리는 자료가 언제 오느냐에 따라 갈린다. 옛 코드끼리 견줘도 다르다.
    """
    tab.page.evaluate("history.back()")
    tab.page.wait_for_timeout(500)
    settle(tab)
    tab.page.evaluate("window.scrollTo({ top: 0, behavior: 'instant' })")
    tab.snap("뒤로 가기", 900)


def named(box: str, text: str) -> str:
    """상자 안에서 글이 꼭 이것인 단추."""
    return f'{box} button:text-is("{text}")'


def write(tab: Tab, target: str, text: str, nth: int = 0) -> None:
    """보이는 칸에 글을 적는다(적기만 하고 장면은 남기지 않는다). 칸이 없으면 그렇게 적는다."""
    box = tab.visible(target)
    if box.count() <= nth:
        tab.log.append(f"{MISSED}{target} [{nth}] 없음")
        return
    box.nth(nth).fill(text)


def reply_to_prompt(tab: Tab, text: str) -> None:
    """이유를 묻는 창에 적을 글을 정해 둔다. 화면을 새로 열면 풀린다."""
    tab.page.evaluate("text => { window.prompt = question => { console.warn('물음 ' + question); return text; }; }", text)


def choose_options(tab: Tab, opener: str, *names: str) -> None:
    """옵션 고르기 창에서 이름으로 찾아 고르고 닫는다."""
    if not tab.click(opener, name="옵션 고르기 창"):
        return
    for name in names:
        write(tab, f"{OPTION_BOX} .wd-madd-search-input", name)
        tab.click(f"{OPTION_BOX} .wd-madd-opt", name=f"{name} 고르기")
    tab.click(f"{OPTION_BOX} .wd-madd-btn--primary", name="고른 것 넣기")
