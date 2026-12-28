"""화면 HTML 에서 모양을 정하는 것을 빼고, 뼈대와 글만 차례대로 적는다.

새 틀로 그린 화면은 클래스와 싣는 파일이 달라 HTML 이 늘 다르다. 뼈대와 글이 같으면 남은 것은 모양뿐이고,
모양은 화면을 띄워 견준다(`same_styles.py`). 뼈대나 글이 다르면 그 까닭을 끝까지 찾는다.
"""
from __future__ import annotations

import re
from html.parser import HTMLParser

LOOKS = {"class", "style"}
#: 파일을 싣거나 화면에 보이지 않는 것. 새 코드는 싣는 파일이 달라 늘 다르다.
LOADED = {"script", "link", "style", "meta", "noscript"}
HOLD_TEXT = LOADED - {"link", "meta"}
#: 옛 스크립트가 차례로 실을 파일의 주소만 적어 둔 빈 요소.
CHAIN = "foms-chain-"
#: 단추를 누를 때 실을 파일의 주소. 새 코드는 묶은 파일 이름이라 개수도 이름도 다르다.
FILE = re.compile(r"/static/\S+\.(?:js|css)(?:\?\S*)?")
NO_END = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}


class Bones(HTMLParser):
    """여는 태그(클래스와 스타일은 뺌) · 닫는 태그 · 글을 한 줄씩 `rows` 에 모은다."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.rows: list[str] = []
        self.hidden = 0
        self.in_chain = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in LOADED:
            self.hidden += tag in HOLD_TEXT
            return
        if (dict(attrs).get("id") or "").startswith(CHAIN):
            self.in_chain = True
            return
        said = ((name, " ".join((value or "").split())) for name, value in attrs if name not in LOOKS)
        kept = sorted((name, value) for name, value in said if not FILE.fullmatch(value))
        self.rows.append("<" + " ".join([tag, *(f'{name}="{value}"' for name, value in kept)]) + ">")

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag not in LOADED:
            self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag: str) -> None:
        if tag in HOLD_TEXT:
            self.hidden = max(0, self.hidden - 1)
        elif self.in_chain:
            self.in_chain = False
        elif tag not in NO_END:
            self.rows.append(f"</{tag}>")

    def handle_data(self, data: str) -> None:
        text = " ".join(data.split())
        if text and not self.hidden:
            self.rows.append(text)


def bones(html: str) -> list[str]:
    """화면 하나의 뼈대와 글."""
    reader = Bones()
    reader.feed(re.sub(r"<!--.*?-->", "", html, flags=re.DOTALL))
    reader.close()
    return reader.rows
