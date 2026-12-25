"""AS 화면 장면들이 함께 쓰는 선택자와 걸음. 묶음은 `as_board.py` 의 RUNS 에 있다. 옛 코드를 지울 때 `as_board*.py` 를 함께 지운다."""
from __future__ import annotations

from tools.qa.behave.tab import Tab

LIST = "/erp/as"
CHART = ".as-rchart"
TEXT = f"{CHART} .as-timeline__text"
SUBMIT = f"{CHART} .as-timeline__submit"
OPEN_CARD = ".erp-as-mobile-card__detail-toggle"
#: 파일을 붙일 때 쓰는 아주 작은 그림(점 하나).
DOT = bytes.fromhex("89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c489"
                    "0000000d49444154789c6360606060000000050001a5f645400000000049454e44ae426082")
SET_VALUE = """(box, value) => {
    box.value = value;
    for (const kind of ['input', 'change']) box.dispatchEvent(new Event(kind, {bubbles: true}));
}"""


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


def set_value(tab: Tab, target: str, value: str, name: str, ms: int = 1200) -> None:
    """날짜 칸처럼 달력이 뜨는 칸의 값을 바꾸고, 값이 바뀐 신호를 준다."""
    box = tab.page.locator(target)
    if not box.count():
        tab.note("바꿀 칸 없음", target)
        return
    box.first.evaluate(SET_VALUE, value)
    tab.snap(name, ms)


def attach(tab: Tab, target: str, name: str, *files: str) -> None:
    """파일 고르는 칸에 작은 그림을 넣는다."""
    box = tab.page.locator(target)
    if not box.count():
        tab.note("파일 칸 없음", target)
        return
    box.first.set_input_files([{"name": file, "mimeType": "image/png", "buffer": DOT} for file in files])
    tab.snap(name, 2500)
