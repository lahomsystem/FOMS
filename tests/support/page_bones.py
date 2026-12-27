"""옛 템플릿과 새 템플릿이 그린 화면을 견줄 때 쓰는 뼈대."""
from __future__ import annotations

from bs4 import BeautifulSoup, Comment, Doctype, NavigableString, Tag


def bones(html: str, *, unseen: tuple[str, ...] = ()) -> list:
    """태그의 여닫음과 글자를 나온 차례대로 늘어놓는다. 이어진 빈칸은 하나로 본다.

    모양과 누름을 다는 방법은 새로 바꿨으므로 style · script · on* · data-* · class 는 보지 않는다.
    더 빼고 볼 속성은 ``unseen`` 에 적는다.
    """
    page = BeautifulSoup(html, "html.parser")
    # foms-chain-* 는 옛 묶음 스크립트가 주소를 읽는 빈 칸이다.
    for gone in page.select("style, script, link[rel~=stylesheet], span[id^=foms-chain-]"):
        gone.decompose()
    found: list = []

    def _kept(name: str) -> bool:
        return name not in ("style", "class", *unseen) and not name.startswith(("on", "data-"))

    def _walk(node: Tag) -> None:
        for child in node.children:
            if isinstance(child, Tag):
                found.append((child.name, {key: value for key, value in child.attrs.items() if _kept(key)}))
                _walk(child)
                found.append(f"</{child.name}>")
            elif isinstance(child, NavigableString) and not isinstance(child, (Comment, Doctype)):
                if text := " ".join(child.split()):
                    found.append(text)

    _walk(page)
    return found
