"""CSS 를 규칙으로 나눠 읽는다. 옮기는 도구와 견주는 도구가 함께 쓴다.

파일은 마디의 줄이다. 마디 하나는 앞에 붙은 주석과 빈 줄까지 가져가서, 마디의 글을 모두 이으면 파일이 된다.
"""
from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass, field

#: 안에 규칙이 드는 @ 구문. 나머지 @ 구문(@keyframes · @font-face 등)은 통째로 규칙 하나로 본다.
GROUPS = ("@media", "@supports", "@container", "@layer", "@scope", "@starting-style", "@document")
_WORD = re.compile(r"""(?P<note>/\*.*?\*/)|(?P<text>"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*')|(?P<url>url\(\s*[^"'()\s][^()]*\))|(?P<skip>\\.)
                       |(?P<mark>[{};()\[\]])|(?P<bad>/\*|["'])""", re.S | re.X)
_SPACE = re.compile(r"\s+")
_CLOSE = {"(": ")", "[": "]"}


class Unreadable(ValueError):
    """읽지 못한 CSS. 글에 파일과 줄을 적는다."""


@dataclass(eq=False)
class Node:
    """마디 하나: 규칙이거나, 규칙을 담은 @media 같은 묶음이거나, @import 같은 한 줄.

    Attributes:
        head: ``{`` 앞의 글(선택자나 조건). 주석을 빼고 빈칸을 줄였다.
        start: 앞 주석까지 넣은 처음 자리.
        at: 선택자가 시작하는 자리.
        end: 끝 자리(``}`` 나 ``;`` 다음).
        inner: ``{`` 다음 자리. 한 줄 구문이면 0.
        kids: 묶음 안의 마디.
    """

    head: str
    start: int
    at: int
    end: int = 0
    inner: int = 0
    kids: list[Node] = field(default_factory=list)
    holder: Node | None = None

    @property
    def group(self) -> bool:
        return bool(self.inner) and self.head.split("(")[0].split(" ")[0].lower() in GROUPS

    def leaves(self) -> Iterator[Node]:
        """안에 든 규칙. 묶음이 아니면 자기 자신."""
        if not self.group:
            yield self
        for kid in self.kids:
            yield from kid.leaves()

    def conditions(self) -> tuple[str, ...]:
        """바깥 묶음의 조건. 바깥 것부터."""
        found: list[str] = []
        holder = self.holder
        while holder:
            found.append(holder.head)
            holder = holder.holder
        return tuple(reversed(found))


class Sheet:
    """CSS 파일 하나.

    Raises:
        Unreadable: 괄호나 따옴표가 맞지 않는다.
    """

    def __init__(self, path: str, text: str) -> None:
        self.path, self.text = path, text.removeprefix("\ufeff")
        self.nodes, end = self._read(0, None)
        self.tail = self.text[end:]

    def line(self, at: int) -> int:
        return self.text.count("\n", 0, at) + 1

    def lines(self, node: Node) -> tuple[int, int]:
        """선택자가 시작하는 줄과 닫는 줄."""
        return self.line(node.at), self.line(node.end - 1)

    def rules(self) -> Iterator[Node]:
        for node in self.nodes:
            yield from node.leaves()

    def declarations(self, node: Node) -> tuple[str, ...]:
        """규칙의 선언. 주석을 빼고 빈칸을 줄였다. 적은 차례대로다."""
        if not node.inner:
            return ()
        text = self.text[node.inner:node.end - 1]
        cuts, depth = [0], 0
        for word in _WORD.finditer(text):
            if word["mark"] in ("(", "[", "{"):
                depth += 1
            elif word["mark"] in (")", "]", "}"):
                depth -= 1
                if word[0] == "}" and not depth:
                    cuts.append(word.end())
            elif word["mark"] == ";" and not depth:
                cuts.append(word.end())
        parts = [squeeze(text[a:b]).removesuffix(";").strip() for a, b in zip(cuts, [*cuts[1:], len(text)], strict=True)]
        return tuple(_declaration(part) for part in parts if part)

    def _fail(self, at: int, why: str) -> Unreadable:
        return Unreadable(f"CSS 를 읽지 못함: {self.path}:{self.line(at)} {why}")

    def _read(self, at: int, holder: Node | None) -> tuple[list[Node], int]:
        """``at`` 부터 마디를 모은다. (마디들, 멈춘 자리). 안쪽이면 닫는 괄호 앞에서 멈춘다."""
        nodes: list[Node] = []
        start, depth = at, 0
        while word := _WORD.search(self.text, at):
            at = word.end()
            if word["bad"]:
                raise self._fail(word.start(), "닫지 않은 주석이나 따옴표")
            mark = word["mark"]
            if mark in ("(", "["):
                depth += 1
            elif mark in (")", "]"):
                depth -= 1
            if depth < 0:
                raise self._fail(word.start(), "괄호가 맞지 않음")
            if mark not in ("{", "}", ";") or (depth and mark == ";"):
                continue
            if depth:
                raise self._fail(word.start(), "괄호가 맞지 않음")
            if mark == "}":
                self._leftover(start, word.start())
                if holder is None:
                    raise self._fail(word.start(), "여는 괄호 없는 }")
                return nodes, start
            start = at = self._node(nodes, holder, start, word)
        self._leftover(start, len(self.text))
        if holder is not None:
            raise self._fail(holder.at, "닫지 않은 {")
        return nodes, start

    def _node(self, nodes: list[Node], holder: Node | None, start: int, word: re.Match[str]) -> int:
        """마디 하나를 더하고 그 끝 자리를 준다."""
        head = squeeze(self.text[start:word.start()])
        node = Node(head, start, _after_notes(self.text, start), holder=holder)
        if word["mark"] == ";":
            if head and not head.startswith("@"):
                raise self._fail(node.at, f"규칙 밖의 글: {head[:40]}")
            node.end = word.end()
            nodes.append(node)
            return node.end
        if not head:
            raise self._fail(word.start(), "선택자 없는 {")
        node.inner = word.end()
        if node.group:
            node.kids, end = self._read(node.inner, node)
            node.end = self._close(end, node)
        else:
            node.head = selector(head) if not head.startswith("@") else head
            node.end = self._close(node.inner, node)
        nodes.append(node)
        return node.end

    def _close(self, at: int, node: Node) -> int:
        """``at`` 부터 짝이 맞는 닫는 괄호의 다음 자리."""
        opened = ["}"]
        while word := _WORD.search(self.text, at):
            at = word.end()
            if word["bad"]:
                raise self._fail(word.start(), "닫지 않은 주석이나 따옴표")
            if word["mark"] in ("{", "(", "["):
                opened.append({"{": "}", **_CLOSE}[word["mark"]])
            elif word["mark"] in ("}", ")", "]"):
                if opened.pop() != word["mark"]:
                    raise self._fail(word.start(), "괄호가 맞지 않음")
                if not opened:
                    return at
        raise self._fail(node.at, "닫지 않은 {")

    def _leftover(self, start: int, end: int) -> None:
        if left := squeeze(self.text[start:end]):
            raise self._fail(start, f"규칙 밖의 글: {left[:40]}")


def _after_notes(text: str, at: int) -> int:
    """빈칸과 주석을 건너뛴 자리."""
    return re.compile(r"(?:\s+|/\*.*?\*/)*", re.S).match(text, at).end()  # type: ignore[union-attr]


def squeeze(text: str) -> str:
    """주석을 빼고 이어진 빈칸을 하나로. 따옴표 안은 그대로 둔다."""
    out, at = [], 0
    for word in _WORD.finditer(text):
        if word["note"] or word["text"]:
            out += [_SPACE.sub(" ", text[at:word.start()]), " " if word["note"] and _glues(text, word) else word["text"] or ""]
            at = word.end()
    out.append(_SPACE.sub(" ", text[at:]))
    return "".join(out).strip()


def _glues(text: str, note: re.Match[str]) -> bool:
    """주석이 두 낱말 사이에 끼어 있는가. ``a/**/b`` 는 낱말 둘이다."""
    return bool(re.match(r"\w", text[note.end():note.end() + 1]) and re.search(r"\w$", text[:note.start()]))


def selector(head: str) -> str:
    """선택자의 빈칸을 한 꼴로."""
    return outside_quotes(r"\s*([,>~]|(?<!\d)\+(?!\d))\s*", r"\1", head)


def _declaration(text: str) -> str:
    if text.startswith("@") or "{" in text:
        return text
    name, colon, value = text.partition(":")
    name = name.strip()
    if not colon:
        return text
    if name.startswith("--"):
        return f"{name}:{value.strip()}"
    value = outside_quotes(r"\s*(,)\s*|\s*(!)\s*(?=important)", lambda found: found[1] or " !", value.strip())
    return f"{name.lower()}:{value}"


def outside_quotes(pattern: str, new: object, text: str) -> str:
    """따옴표 밖에서만 바꾼다."""
    parts = re.split(r"""("(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*')""", text)
    return "".join(part if at % 2 else re.sub(pattern, new, part) for at, part in enumerate(parts))  # type: ignore[call-overload]


def split_top(text: str, mark: str = ",") -> list[str]:
    """괄호와 따옴표 밖의 ``mark`` 에서 나눈다."""
    parts, depth, at = [], 0, 0
    for word in re.finditer(r"""\\.|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|[(\[)\]]|""" + re.escape(mark), text, re.S):
        if word[0] in ("(", "["):
            depth += 1
        elif word[0] in (")", "]"):
            depth -= 1
        elif word[0] == mark and not depth:
            parts.append(text[at:word.start()])
            at = word.end()
    return [part.strip() for part in [*parts, text[at:]]]
