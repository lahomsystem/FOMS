"""고른 규칙으로 새 CSS 의 글을 만든다. 규칙의 글자는 옛것 그대로 두고, 상대 길로 적은 url() 만 새 폴더에 맞춘다."""
from __future__ import annotations

import posixpath
import re
from collections.abc import Collection, Iterator

from tools.qa.css_rules import Node, Sheet
from tools.qa.css_table import NewSheet, Pick

LONGEST_FILE = 500
URL = re.compile(r"""url\(\s*(?P<quote>['"]?)(?P<path>[^'"()]+?)(?P=quote)\s*\)""", re.I)
ELSEWHERE = re.compile(r"[a-z][a-z0-9+.-]*:|[/#]", re.I)


def moved_url(path: str, old: str, new: str) -> str:
    """``old`` 파일에 적은 url 을 ``new`` 파일에서 같은 파일을 가리키게 고친다. 상대 길이 아니면 그대로다."""
    if ELSEWHERE.match(path):
        return path
    target = file_of(path, old)
    tail = path[len(re.split(r"[?#]", path)[0]):]
    return posixpath.relpath(target, posixpath.dirname(new) or ".") + tail


def file_of(path: str, sheet: str) -> str:
    """``sheet`` 에 적은 상대 길이 가리키는 파일."""
    return posixpath.normpath(posixpath.join(posixpath.dirname(sheet), re.split(r"[?#]", path)[0]))


def relative_urls(text: str) -> list[str]:
    return [found["path"] for found in URL.finditer(text) if not ELSEWHERE.match(found["path"])]


def _with_urls(text: str, old: str, new: str) -> str:
    def swap(found: re.Match[str]) -> str:
        path = found["path"]
        return found[0].replace(path, moved_url(path, old, new))

    return URL.sub(swap, text)


def write_sheet(new: NewSheet) -> tuple[dict[str, str], list[str]]:
    """새 파일 하나의 글. 500줄이 넘으면 규칙 경계에서 가르고, 표에 적은 파일에는 싣는 차례만 남긴다.

    Returns:
        (파일 → 글, 눈으로 볼 것)
    """
    about = f"/* {new.about} */\n" if new.about else ""
    blocks = [_with_urls(block, pick.sheet.path, new.path) for pick in new.picks for block in _blocks(pick)]
    text = about + "".join(blocks)
    if _count(text) <= LONGEST_FILE:
        return {new.path: text}, []
    parts, notes = _parts(blocks)
    if len(parts) < 2:
        return {new.path: text}, notes
    stem = new.path.removesuffix(".css")
    files = {f"{stem}-{at}.css": part.lstrip("\n") for at, part in enumerate(parts, 1)}
    names = [posixpath.basename(path) for path in files]
    return {new.path: about + "".join(f"@import './{name}';\n" for name in names), **files}, notes


def _blocks(pick: Pick) -> Iterator[str]:
    """고른 규칙을 최상위 마디마다 글로. 큰 묶음은 가를 수 있게 규칙마다 조건을 다시 감싼다."""
    sheet = pick.sheet
    kept = frozenset(pick.rules)
    texts = [(node, text) for node in sheet.nodes if (text := _text(sheet, node, kept, pick.whole))]
    for at, (node, text) in enumerate(texts):
        text = text if at or pick.whole else text.lstrip("\r\n")
        yield from _wrapped(sheet, node, kept, pick.whole) if _count(text) > LONGEST_FILE and node.group else [text]
    if pick.whole:
        yield sheet.tail
    elif texts:
        yield "\n"


def _text(sheet: Sheet, node: Node, kept: Collection[Node], whole: bool) -> str:
    """마디에서 고른 규칙만 남긴 글. 하나도 안 골랐으면 빈 글."""
    if whole or all(leaf in kept for leaf in node.leaves()) and (node in kept or node.kids):
        return sheet.text[node.start:node.end]
    kids = "".join(_text(sheet, kid, kept, whole) for kid in node.kids)
    if not kids:
        return ""
    close = sheet.text[node.kids[-1].end:node.end] if node.kids else "}"
    return sheet.text[node.start:node.inner] + kids + (close if not close.strip(" \t\r\n}") else "\n}")


def _wrapped(sheet: Sheet, node: Node, kept: Collection[Node], whole: bool) -> Iterator[str]:
    """큰 묶음을 여럿으로 가른 글. 조각마다 같은 조건을 다시 적는다."""
    head, first = sheet.text[node.at:node.inner], sheet.text[node.start:node.inner]
    room = LONGEST_FILE - _count(first) - 2
    held = ""
    for kid in node.kids:
        text = _text(sheet, kid, kept, whole)
        for each in _wrapped(sheet, kid, kept, whole) if _count(text) > room and kid.group else [text]:
            if held and _count(held + each) > room:
                yield f"{first}{held}\n}}"
                first, held = "\n" + head, ""
            held += each
    if held:
        yield f"{first}{held}\n}}"


def _parts(blocks: list[str]) -> tuple[list[str], list[str]]:
    """500줄을 넘기지 않게 차례대로 담는다."""
    parts, notes = [""], []
    for block in blocks:
        if parts[-1].strip() and _count(parts[-1] + block) > LONGEST_FILE:
            parts[-1] = parts[-1].rstrip("\n") + "\n"
            parts.append("")
        parts[-1] += block
        if _count(block) > LONGEST_FILE:
            notes.append(f"규칙 하나가 {_count(block)}줄이라 가르지 못함: {block.strip()[:50]}")
    return [*parts[:-1], parts[-1].rstrip("\n") + "\n"], notes


def _count(text: str) -> int:
    return text.count("\n") + (not text.endswith("\n") and bool(text))
