"""AS 화면 장면들이 함께 쓰는 선택자와 걸음. 묶음은 `as_board.py` 의 RUNS 에 있다. 옛 코드를 지울 때 `as_board*.py` 를 함께 지운다."""
from __future__ import annotations

from typing import Any

from playwright.sync_api import TimeoutError as TooLate

from tools.qa.behave.tab import Tab

LIST = "/erp/as"
CHART = ".as-rchart"
TEXT = f"{CHART} .as-timeline__text"
SUBMIT = f"{CHART} .as-timeline__submit"
OPEN_CARD = ".erp-as-mobile-card__detail-toggle"
#: 파일을 붙일 때 쓰는 아주 작은 그림(점 하나).
DOT = bytes.fromhex("89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c489"
                    "0000000d49444154789c6360606060000000050001a5f645400000000049454e44ae426082")
#: 저장한 뒤 목록이 다시 열리면 그 주문의 줄을 잠깐 칠한다. 칠하기 시작할 때까지, 칠이 지워질 때까지 기다리는 시간.
PAINT_MS = 9000
PAINTED = "() => document.querySelector('.table-info') !== null"
#: 목록이 한 번 더 다시 그려지면 칠도 다시 한다. 칠이 없는 채로 이만큼 지나야 끝난 것이다.
FADED = """() => {
    if (document.querySelector('.table-info')) window.qaFadedAt = 0;
    else window.qaFadedAt = window.qaFadedAt || performance.now();
    return window.qaFadedAt > 0 && performance.now() - window.qaFadedAt > 2000;
}"""
#: 화면이 뽑는 무작위 수를 차례가 정해진 수로 바꾼다. 올리는 파일마다 붙이는 이름표가 옛것과 새것에서 같게 나온다.
STEADY_RANDOM = """Math.random = () => {
    const turn = Number(sessionStorage.getItem('qa-random') || 0) + 1;
    sessionStorage.setItem('qa-random', String(turn));
    return (turn * 0.6180339887498949) % 1;
};"""
SET_VALUE = """(box, value) => {
    box.value = value;
    for (const kind of ['input', 'change']) box.dispatchEvent(new Event(kind, {bubbles: true}));
}"""


def steady_random(tab: Tab) -> None:
    """파일을 올리는 묶음 맨 앞에서 부른다."""
    tab.page.add_init_script(STEADY_RANDOM)


def after_paint(tab: Tab, name: str) -> None:
    """저장한 뒤 다시 열린 목록에서 찾은 줄의 칠이 지워지기를 기다렸다가 적는다. 칠하는 때는 돌릴 때마다 조금씩 다르다."""
    tab.page.evaluate("() => { window.qaFadedAt = 0; }")
    for wait in (PAINTED, FADED):
        try:
            tab.page.wait_for_function(wait, timeout=PAINT_MS)
        except TooLate:
            break  # 목록을 다시 열지 않는 저장이다
    tab.snap(name, 300)


def reopens(tab: Tab, target: str, name: str = "") -> None:
    """누르면 저장하고 목록을 다시 여는 단추를 누른다."""
    if tab.press(target, ms=0):
        after_paint(tab, name or f"누름 {target}")


def one_by_one(tab: Tab, later: str) -> None:
    """이름이 `later` 인 파일은 함께 고른 앞 파일이 다 올라간 뒤에 보낸다. 닿는 차례가 돌릴 때마다 달라 번호가 뒤바뀐다."""
    held: list[Any] = []
    sent: list[Any] = []

    def is_upload(request: Any) -> bool:
        return request.method == "POST" and request.url.endswith("/attachments")

    def hold(route: Any) -> None:
        is_later = is_upload(route.request) and later.encode() in (route.request.post_data_buffer or b"")
        if is_later and not sent:
            held.append(route)
        else:
            route.continue_()

    def let_go(request: Any) -> None:
        if is_upload(request):
            sent.append(request)
            while held:
                held.pop().continue_()

    tab.page.route("**/api/orders/*/attachments", hold)
    tab.page.on("requestfinished", let_go)


def row(number: int) -> str:
    """PC 표에서 그 주문의 줄."""
    return f"#as-row-{number}"


def card(number: int) -> str:
    """휴대폰에서 그 주문의 카드."""
    return f"#as-card-{number}"


def only(tab: Tab, name: str, tail: str = "") -> None:
    """그 손님만 남긴 목록을 연다. 화면이 작아야 요소마다 모양까지 빨리 잰다."""
    tab.go(f"{LIST}?q={name}{tail}", f"{name} 목록")


def opened(tab: Tab, name: str, number: int, tail: str = "") -> None:
    """그 손님의 기록 창을 편다."""
    only(tab, name, tail)
    if not tab.visible(CHART).count():
        tab.click(f"{row(number)} .as-tl-cell__expand", name=f"{name} 기록 펼침", ms=1500)


def write(tab: Tab, target: str, text: str) -> None:
    """보이는 첫 칸에 글을 적는다. 칸이 없으면 없다고 남긴다."""
    box = tab.visible(target)
    if not box.count():
        tab.note("적을 칸 없음", target)
        return
    box.first.fill(text)


def set_value(tab: Tab, target: str, value: str, name: str, ms: int = 1200, reopen: bool = False) -> None:
    """날짜 칸처럼 달력이 뜨는 칸의 값을 바꾸고, 값이 바뀐 신호를 준다. `reopen` 은 저장하면 목록이 다시 열리는 칸이다."""
    box = tab.page.locator(target)
    if not box.count():
        tab.note("바꿀 칸 없음", target)
        return
    box.first.evaluate(SET_VALUE, value)
    if reopen:
        after_paint(tab, name)
    else:
        tab.snap(name, ms)


def attach(tab: Tab, target: str, name: str, *files: str) -> None:
    """파일 고르는 칸에 작은 그림을 넣는다."""
    box = tab.page.locator(target)
    if not box.count():
        tab.note("파일 칸 없음", target)
        return
    box.first.set_input_files([{"name": file, "mimeType": "image/png", "buffer": DOT} for file in files])
    tab.snap(name, 2500)
