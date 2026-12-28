"""템플릿을 Jinja 구문 나무로 읽고, include 를 모두 펼쳐 처음부터 끝까지 한 줄로 늘어놓는다. 두 화면을 이 줄끼리 견준다."""
from __future__ import annotations

import re
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field

from jinja2 import Environment, TemplateSyntaxError, nodes

from tools.qa.code_tree import Tree
from tools.qa.template_table import HOME, lines_of

TEXT, VALUE, BLOCK = "글", "값", "문"
CALLS = (nodes.Include, nodes.Extends, nodes.Import, nodes.FromImport)
#: 이 칸에는 또 다른 문이 든다. 나머지 칸은 식이다.
INNER = ("body", "elif_", "else_")
ENV = Environment()
_OPENED = re.compile(r"[ \t]*<(?:link|script)\b[^<>]*$", re.I)
_CLOSED = re.compile(r"[^<>]*>(?:\s*</script>)?", re.I)
_RAW = ("script", "style", "pre", "textarea")


class Broken(ValueError):
    """템플릿을 읽지 못했다."""


@dataclass(frozen=True)
class Event:
    """늘어놓은 것 하나. 글자 · 값 하나 · 문의 처음이나 끝."""

    kind: str
    text: str
    path: str
    line: int

    @property
    def key(self) -> tuple[str, str]:
        return self.kind, self.text


@dataclass(eq=False)
class Edge:
    """include 하나(또는 맨 처음 파일).

    Attributes:
        name: 적힌 이름. ``templates/`` 는 뗀다.
        start: 이 앞에 있던 문과 값의 수. 양쪽에서 같은 자리인지 볼 때 쓴다.
        kids: 이 파일 안의 include 마디 → 그 include.
        joined: 반대쪽에는 이 include 가 없다. 그러니 펼쳐도 뜻이 같은지 따로 보아야 한다.
    """

    name: str
    path: str
    holder: Edge | None = None
    line: int = 0
    start: int = 0
    end: int = 0
    kids: dict[int, Edge] = field(default_factory=dict)
    joined: bool = False


@dataclass
class Page:
    """펼친 템플릿 하나. ``calls`` 는 펼치지 않고 이름으로만 남은 템플릿(extends · import 등)이다."""

    root: Edge
    events: list[Event] = field(default_factory=list)
    calls: list[tuple[str, str]] = field(default_factory=list)
    edges: list[Edge] = field(default_factory=list)


@dataclass(frozen=True)
class Slice:
    """파일의 일부를 한 파일처럼 읽을 때 쓰는 글."""

    text: str
    path: str = ""
    first: int = 1


def _keep_old_side(tree: nodes.Node, switches: frozenset[str]) -> None:
    """``switches`` 의 갈림 줄을 ``{% else %}`` 쪽 내용으로 바꿔 끼운다. 갈림 줄 안의 갈림 줄도 벗긴다."""
    for key in ("body", "else_"):
        body = getattr(tree, key, None) or []
        if any(_splits(node, switches) for node in body):
            setattr(tree, key, _joined(kept for node in body for kept in _old_side(node, switches)))
    for node in tree.iter_child_nodes():
        _keep_old_side(node, switches)


def _splits(node: nodes.Node, switches: frozenset[str]) -> bool:
    return isinstance(node, nodes.If) and not node.elif_ and _switch_of(node.test) in switches


def _old_side(node: nodes.Node, switches: frozenset[str]) -> Iterator[nodes.Node]:
    if not _splits(node, switches):
        yield node
        return
    for inner in node.else_:
        yield from _old_side(inner, switches)


def _joined(body: Iterable[nodes.Node]) -> list[nodes.Node]:
    """갈림 줄 앞뒤로 나뉘어 있던 글을 잇는다. 싣는 태그를 줄째 뺄 때 한 줄이 한 덩이여야 앞뒤의 빈칸까지 빠진다."""
    out: list[nodes.Node] = []
    for node in body:
        if not isinstance(node, nodes.Output) or not out or not isinstance(out[-1], nodes.Output):
            out.append(node)
            continue
        left, right = out[-1].nodes, node.nodes
        last, first = left[-1], right[0]
        # 줄이 이어지지 않는 글까지 붙이면 다른 자리를 알릴 때 줄 번호가 밀린다.
        if isinstance(last, nodes.TemplateData) and isinstance(first, nodes.TemplateData) and last.lineno + last.data.count("\n") == first.lineno:
            last.data += first.data
            right = right[1:]
        left += right
    return out


def _switch_of(test: nodes.Node) -> str:
    """``area_is_new('<스위치>')`` 의 스위치. 다른 조건이면 빈 글."""
    if not isinstance(test, nodes.Call) or not isinstance(test.node, nodes.Name) or test.node.name != "area_is_new":
        return ""
    name = test.args[0] if len(test.args) == 1 else None
    return name.value if isinstance(name, nodes.Const) and isinstance(name.value, str) else ""


def constant(node: nodes.Node) -> str:
    """부르는 템플릿의 이름. 그때그때 정하는 이름이면 빈 글."""
    template = getattr(node, "template", None)
    return template.value if isinstance(template, nodes.Const) and isinstance(template.value, str) else ""


def asset_of(node: nodes.Node) -> nodes.Const | None:
    """``asset_url('x')`` 나 ``url_for('static', filename='x')`` 의 'x' 자리. 아니면 None."""
    if not isinstance(node, nodes.Call) or not isinstance(node.node, nodes.Name):
        return None
    if node.node.name == "asset_url":
        found = node.args[0] if node.args else None
    elif node.node.name == "url_for" and node.args and getattr(node.args[0], "value", "") == "static":
        found = next((pair.value for pair in node.kwargs if pair.key == "filename"), None)
    else:
        return None
    return found if isinstance(found, nodes.Const) and isinstance(found.value, str) else None


class Shelf:
    """템플릿 한 벌. 표대로 바꾼 셈 치고 읽을 수도 있다.

    Attributes:
        extra: 폴더에 없는(아직 쓰지 않은) 파일이나 파일의 일부.
        names: 읽으면서 바꿔 적을 템플릿 이름.
        assets: 읽으면서 바꿔 적을 CSS · 스크립트의 길.
        switches: 옛 파일에서 갈림 줄을 벗길 스위치. ``{% if area_is_new('<스위치>') %}`` 자리에 ``{% else %}`` 쪽만 남긴다.
            새 파일이 놓이는 ``templates/<스위치>/`` 의 갈림 줄은 그대로 둔다.
    """

    def __init__(self, tree: Tree, extra: dict[str, Slice] | None = None,
                 names: dict[str, str] | None = None, assets: dict[str, str] | None = None,
                 switches: frozenset[str] = frozenset()) -> None:
        self.tree, self.extra, self.names, self.assets, self.switches = tree, extra or {}, names or {}, assets or {}, switches
        self._read: dict[str, nodes.Template] = {}
        self._items: dict[str, list[Event | nodes.Include]] = {}
        self._called: dict[int, str] = {}

    def has(self, path: str) -> bool:
        return path in self.extra or self.tree.has(path)

    def text(self, path: str) -> str:
        return self.extra[path].text if path in self.extra else self.tree.raw(path)

    def where(self, path: str, line: int) -> str:
        """사람이 찾아갈 자리."""
        part = self.extra.get(path)
        return f"{part.path or path}:{line + part.first - 1}" if part else f"{path}:{line}"

    def parsed(self, path: str) -> nodes.Template:
        """구문 나무. 부르는 이름과 싣는 길은 표대로 바꿔 둔다.

        Raises:
            Broken: 파일이 없거나 Jinja 문법이 틀렸다.
        """
        if path not in self._read:
            if not self.has(path):
                raise Broken(f"템플릿이 없음: {path}")
            try:
                tree = ENV.parse(self.text(path).removeprefix("\ufeff"))
            except TemplateSyntaxError as err:
                raise Broken(f"템플릿을 읽지 못함: {self.where(path, err.lineno)} {err.message}") from err
            if not path.startswith(tuple(f"{HOME}{switch}/" for switch in self.switches)):
                _keep_old_side(tree, self.switches)
            for node in tree.find_all(CALLS):
                self._called[id(node)] = constant(node)
                for const in [node.template, *node.template.find_all(nodes.Const)]:
                    if isinstance(const, nodes.Const) and isinstance(const.value, str):
                        const.value = self.names.get(const.value, const.value)
            self._read[path] = tree
        return self._read[path]

    def called(self, node: nodes.Node) -> str:
        """바꾸기 전에 적혀 있던 이름."""
        return self._called.get(id(node), "")

    def spreads(self, node: nodes.Include) -> str:
        """이 include 를 펼칠 수 있으면 그 파일의 경로, 아니면 빈 글."""
        name = self.called(node)
        path = HOME + name
        if not name or not node.with_context or not self.has(path):
            return ""
        return "" if self.parsed(path).find(nodes.Extends) else path

    # 파일 하나

    def items(self, path: str) -> list[Event | nodes.Include]:
        """파일 하나를 늘어놓은 것. include 는 마디째 둔다."""
        if path not in self._items:
            out: list[Event | nodes.Include] = []
            self._walk(self.parsed(path).body, path, out, set())
            self._items[path] = out
        return self._items[path]

    def _walk(self, body: Iterable[nodes.Node], path: str, out: list[Event | nodes.Include], loaded: set[str]) -> None:
        for node in body:
            if isinstance(node, nodes.Output):
                self._output(node, path, out, loaded)
            elif isinstance(node, nodes.Include):
                out.append(node)
            else:
                self._statement(node, path, out, loaded)

    def _statement(self, node: nodes.Node, path: str, out: list[Event | nodes.Include], loaded: set[str]) -> None:
        name = type(node).__name__
        for const in _assets_in(value for key, value in node.iter_fields() if key not in INNER):
            const.value = self.assets.get(const.value) or const.value
        head = ", ".join(f"{key}={value!r}" for key, value in node.iter_fields() if key not in INNER)
        out.append(Event(BLOCK, f"{name}({head})", path, node.lineno))
        for key in INNER:
            if inner := getattr(node, key, None):
                out.append(Event(BLOCK, f"{name}.{key}", path, inner[0].lineno))
                self._walk(inner, path, out, set(loaded))
        out.append(Event(BLOCK, f"{name} 끝", path, node.lineno))

    def _output(self, node: nodes.Output, path: str, out: list[Event | nodes.Include], loaded: set[str]) -> None:
        cut = False
        for child in node.nodes:
            if isinstance(child, nodes.TemplateData):
                text = child.data
                if cut:
                    text = _after_tag(text, out)
                    cut = False
                out.append(Event(TEXT, text, path, child.lineno))
                continue
            cut = self._swap(child, out, loaded)
            if not cut:
                out.append(Event(VALUE, repr(child), path, child.lineno))

    def _swap(self, child: nodes.Node, out: list[Event | nodes.Include], loaded: set[str]) -> bool:
        """싣는 길을 표대로 바꾼다. 줄째 빼야 하면 앞쪽 태그를 지우고 True."""
        direct = asset_of(child)
        gone = direct is not None and self.assets.get(direct.value) == ""
        for const in _assets_in([child]):
            const.value = self.assets.get(const.value) or const.value
        if direct is None:
            return False
        again = direct.value in loaded and direct.value in self.assets.values()
        loaded.add(direct.value)
        last = out[-1] if out else None
        if not (gone or again) or not isinstance(last, Event) or last.kind != TEXT or not (found := _OPENED.search(last.text)):
            return False
        out[-1] = Event(TEXT, last.text[:found.start()], last.path, last.line)
        return True

    # 펼치기

    def page(self, path: str) -> Page:
        """include 를 모두 펼친다.

        Raises:
            Broken: 읽지 못한 템플릿이 있다.
        """
        page = Page(Edge(path.removeprefix(HOME), path))
        self._spread(page, page.root, (path,), 0)
        return page

    def _spread(self, page: Page, edge: Edge, stack: tuple[str, ...], count: int) -> int:
        for item in self.items(edge.path):
            if isinstance(item, Event):
                page.events.append(item)
                count += item.kind != TEXT
                self._note_call(page, item, edge.path)
                continue
            target = self.spreads(item)
            if not target or target in stack:
                page.events.append(Event(BLOCK, repr(item), edge.path, item.lineno))
                page.calls.append((constant(item), self.called(item)))
                count += 1
                continue
            kid = Edge(self.called(item), target, edge, item.lineno, count)
            edge.kids[id(item)] = kid
            page.edges.append(kid)
            count = kid.end = self._spread(page, kid, (*stack, target), count)
        return count

    def _note_call(self, page: Page, event: Event, path: str) -> None:
        if event.kind == BLOCK and event.text.startswith(("Extends(", "Import(", "FromImport(")):
            for node in self.parsed(path).find_all((nodes.Extends, nodes.Import, nodes.FromImport)):
                call = (constant(node), self.called(node))
                if node.lineno == event.line and call not in page.calls:
                    page.calls.append(call)


def _assets_in(values: Iterable[object]) -> list[nodes.Const]:
    """식들 안에 적힌 CSS · 스크립트의 길."""
    found = []
    for value in values:
        for node in value if isinstance(value, list) else [value]:
            if isinstance(node, nodes.Node):
                found += [const for each in [node, *node.find_all(nodes.Call)] if (const := asset_of(each))]
    return found


def _after_tag(text: str, out: list[Event | nodes.Include]) -> str:
    """뺀 태그의 뒤쪽을 지운다. 태그만 있던 줄이면 줄 끝까지 지운다."""
    text = text[found.end():] if (found := _CLOSED.match(text)) else text
    before = out[-1]
    alone = isinstance(before, Event) and (not before.text or before.text.endswith("\n"))
    return re.sub(r"^[ \t]*(?:\n|$)", "", text, count=1) if alone else text


# 견줄 수 있게 고르기

def _chunks(events: Iterable[Event]) -> Iterator[list[Event] | Event]:
    """이어진 글자를 한 묶음으로 모은다."""
    held: list[Event] = []
    for event in events:
        if event.kind == TEXT:
            held.append(event)
            continue
        if held:
            yield held
            held = []
        yield event
    if held:
        yield held


def exact(events: Iterable[Event]) -> list[Event]:
    """글자를 줄마다 나눈 것. 빈칸까지 그대로다."""
    return _tokens(events, None, r"[^\n]*\n|[^\n]+")


def spaced(events: Iterable[Event]) -> list[Event]:
    """이어진 빈칸을 한 칸으로 친 것. 따옴표 안과 script · style · pre · textarea 안은 그대로 둔다."""
    return _tokens(events, Spaces(), r"[^ ]* |[^ ]+")


def _tokens(events: Iterable[Event], change: Spaces | None, pattern: str) -> list[Event]:
    out: list[Event] = []
    for chunk in _chunks(events):
        if isinstance(chunk, Event):
            out.append(chunk)
            if change:
                change.last = ""
            continue
        text, starts = "", []
        for event in chunk:
            for number, line in enumerate(lines_of(event.text)):
                starts.append((len(text), event.path, event.line + number))
                text += change(line) if change else line
        at = 0
        for found in re.finditer(pattern, text):
            while at + 1 < len(starts) and starts[at + 1][0] <= found.start():
                at += 1
            out.append(Event(TEXT, found[0], *starts[at][1:]))
    return out


class Spaces:
    """글자를 차례로 받아 뜻 없는 빈칸을 줄인다. 태그 안 · 따옴표 안인지를 이어서 기억한다."""

    def __init__(self) -> None:
        self.tag, self.quote, self.raw, self.last = "", "", "", ""

    def __call__(self, text: str) -> str:
        out = []
        at = 0
        while at < len(text):
            step = self._step(text, at)
            piece = text[at:at + step]
            if piece.isspace() and not self.quote and not self.raw:
                piece = "" if self.last == " " else " "
            if piece:
                out.append(piece)
                self.last = piece[-1]
            at += step
        return "".join(out)

    def _step(self, text: str, at: int) -> int:
        """한 번에 볼 글자 수를 주고, 지금 어디 안인지를 고친다."""
        char = text[at]
        if self.raw:
            end = "-->" if self.raw == "!--" else f"</{self.raw}"
            if text[at:at + len(end)].lower() == end:
                self.tag, self.raw = ("" if end == "-->" else end[1:]), ""
                return len(end)
            return 1
        if self.quote:
            self.quote = "" if char == self.quote else self.quote
            return 1
        if self.tag:
            return self._in_tag(char)
        if found := re.compile(r"<(!--|/?[A-Za-z][\w-]*)").match(text, at):
            name = found[1].lower()
            self.raw, self.tag = ("!--", "") if name == "!--" else ("", name)
            return len(found[0])
        return 1

    def _in_tag(self, char: str) -> int:
        if char in "\"'":
            self.quote = char
        elif char == ">":
            self.raw, self.tag = (self.tag if self.tag in _RAW else ""), ""
        return 1
