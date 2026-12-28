"""그려진 화면을 태그 · 속성 · 글자의 목록으로 바꾼다. 줄바꿈과 들여쓰기만 다른 두 화면을 견줄 때 쓴다."""
from __future__ import annotations

from html.parser import HTMLParser

#: 새 화면에서 이름이나 자리가 바뀌는 것이 당연한 태그.
FILES = frozenset({"link", "script", "style"})


class _Parts(HTMLParser):
    def __init__(self, new_classes: str) -> None:
        super().__init__(convert_charrefs=True)
        self._new_classes = new_classes
        self._skip = ""
        self.parts: list[tuple] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in FILES and ("type", "application/json") not in attrs:
            self._skip = "" if tag == "link" else tag
            return
        values = {name: value for name, value in attrs if name != "style"}
        names = [name for name in (values.pop("class", None) or "").split() if not name.startswith(self._new_classes)]
        self.parts.append((tag, sorted(names), sorted(values.items())))

    def handle_endtag(self, tag: str) -> None:
        if tag in FILES:
            self._skip = ""
        else:
            self.parts.append(("/", tag))

    def handle_data(self, data: str) -> None:
        text = " ".join(data.split())
        if text and not self._skip:
            self.parts.append(("글자", text))


def page_parts(html: str, new_classes: str) -> list[tuple]:
    """``<main`` 부터 끝까지의 태그 · 속성 · 글자.

    ``style`` 속성과, 그것 대신 새로 붙인 클래스(``new_classes`` 로 시작하는 이름)는 뺀다. 모양이 같은지는 화면 견주기가 본다.
    """
    reader = _Parts(new_classes)
    reader.feed(html[html.index("<main"):])
    return reader.parts
