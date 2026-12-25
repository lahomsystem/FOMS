"""템플릿 한 조각을 include 로 떼어도(또는 include 를 펼쳐도) 뜻이 같은지 본다.

include 로 부른 파일은 바깥에서 정한 이름을 읽을 수 있지만, 거기서 정한 이름은 바깥에 남지 않는다. ``loop`` · ``caller`` · ``super()`` 처럼
적힌 자리에서만 통하는 이름도 있다. 이름을 읽고 정하는 자리를 차례대로 늘어놓고, 조각과 둘레가 이름을 주고받는지를 본다.
"""
from __future__ import annotations

from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass, field

from jinja2 import nodes

from tools.qa.template_table import HOME
from tools.qa.template_tree import Edge, Shelf, constant

#: 매크로나 블록 안에서 Jinja 가 넣어 주는 이름.
GIVEN = ("caller", "varargs", "kwargs", "super", "self")
ANY = "*"


@dataclass(eq=False)
class Frame:
    """이름이 사는 범위. for · macro · block · with 는 저마다 새 범위를 만들고 if 는 만들지 않는다."""

    kind: str
    parent: Frame | None = None
    looping: bool = False

    def up(self) -> Iterator[Frame]:
        """자기부터 바깥으로."""
        here: Frame | None = self
        while here:
            yield here
            here = here.parent


@dataclass(frozen=True, eq=False)
class Use:
    """이름 하나를 읽거나 정한 자리.

    Attributes:
        certain: 조건 없이 정하는가.
        lasting: 매크로나 import 로 만든 이름인가.
        inside: 이 자리를 품은, 펼친 include 들.
        at: 파일 안의 차례.
    """

    name: str
    stores: bool
    frame: Frame
    line: int
    certain: bool = True
    lasting: bool = False
    inside: tuple[Edge, ...] = ()
    at: int = 0


@dataclass
class Trace:
    """파일 하나의 이름 쓰임. ``spots`` 는 펼친 include 가 놓인 범위다."""

    uses: list[Use] = field(default_factory=list)
    spots: dict[Edge, Frame] = field(default_factory=dict)
    odd: list[tuple[str, tuple[Edge, ...]]] = field(default_factory=list)
    extends: bool = False
    named: dict[str, list[Use]] = field(default_factory=dict)

    def add(self, name: str, stores: bool, frame: Frame, line: int, inside: tuple[Edge, ...],
            certain: bool = True, lasting: bool = False) -> None:
        use = Use(name, stores, frame, line, certain, lasting, inside, len(self.uses))
        self.uses.append(use)
        self.named.setdefault(name, []).append(use)

    def reaches(self, use: Use, frame: Frame) -> bool:
        """이 자리의 이름이 ``frame`` 의 이름인가. 그 사이 범위에서 먼저 정했거나 block 을 지나면 아니다."""
        for each in use.frame.up():
            if each is frame:
                return True
            if each.kind == "Block" or any(other.stores and other.certain and other.frame is each and other.at <= use.at
                                           for other in self.named[use.name]):
                return False
        return False


class Tracer:
    """파일 하나를 읽어 Trace 를 만든다. 짝이 없는 include 는 그 자리에 펼친 것으로 본다."""

    def __init__(self, shelf: Shelf) -> None:
        self.shelf = shelf
        self._free: dict[str, frozenset[str]] = {}

    def trace(self, edge: Edge) -> Trace:
        out = Trace()
        self._body(self.shelf.parsed(edge.path).body, Frame("파일"), (out, edge, ()), False)
        return out

    def free(self, path: str) -> frozenset[str]:
        """이 파일이 바깥에서 받아 읽는 이름."""
        if path not in self._free:
            self._free[path] = frozenset()  # 서로 부르는 파일
            uses = self.trace(Edge(path, path)).uses
            self._free[path] = frozenset(use.name for at, use in enumerate(uses) if not use.stores and not _settled(uses, at))
        return self._free[path]

    def _body(self, body: Iterable[nodes.Node], frame: Frame, at: tuple[Trace, Edge, tuple[Edge, ...]], maybe: bool) -> None:
        for node in body:
            self._node(node, frame, at, maybe)

    def _node(self, node: nodes.Node, frame: Frame, at: tuple[Trace, Edge, tuple[Edge, ...]], maybe: bool) -> None:
        out, _, inside = at
        if isinstance(node, (nodes.Name, nodes.NSRef)):
            stores = isinstance(node, nodes.Name) and node.ctx != "load"
            out.add(node.name, stores, frame, node.lineno, inside, not maybe)
        elif isinstance(node, nodes.If):
            self._node(node.test, frame, at, maybe)
            self._body([*node.body, *node.elif_, *node.else_], frame, at, True)
        elif isinstance(node, nodes.Include):
            self._include(node, frame, at, maybe)
        elif isinstance(node, (nodes.Import, nodes.FromImport, nodes.Extends)):
            self._call(node, frame, at, maybe)
        elif isinstance(node, _SCOPED):
            self._scoped(node, frame, at, maybe)
        elif isinstance(node, (nodes.Assign, nodes.AssignBlock)):
            self._assign(node, frame, at, maybe)
        else:
            self._body(node.iter_child_nodes(), frame, at, maybe)

    def _include(self, node: nodes.Include, frame: Frame, at: tuple[Trace, Edge, tuple[Edge, ...]], maybe: bool) -> None:
        out, edge, inside = at
        self._node(node.template, frame, at, maybe)
        kid = edge.kids.get(id(node))
        if kid and kid.joined:
            out.spots[kid] = frame
            self._body(self.shelf.parsed(kid.path).body, frame, (out, kid, (*inside, kid)), maybe)
        elif node.with_context:
            self._reads(node, frame, at)

    def _reads(self, node: nodes.Node, frame: Frame, at: tuple[Trace, Edge, tuple[Edge, ...]]) -> None:
        """부르는 파일이 읽는 이름을 이 자리에서 읽은 것으로 친다."""
        path = HOME + self.shelf.called(node)
        known = constant(node) and self.shelf.has(path)
        for name in sorted(self.free(path)) if known else (ANY,) if not constant(node) else ():
            at[0].add(name, False, Frame("부른 파일", frame), node.lineno, at[2])

    def _call(self, node: nodes.Node, frame: Frame, at: tuple[Trace, Edge, tuple[Edge, ...]], maybe: bool) -> None:
        out, _, inside = at
        self._node(node.template, frame, at, maybe)
        if isinstance(node, nodes.Extends):
            out.extends = out.extends or not inside
            out.odd.append(("extends", inside))
            return
        if node.with_context:
            self._reads(node, frame, at)
        names = [node.target] if isinstance(node, nodes.Import) else [n[1] if isinstance(n, tuple) else n for n in node.names]
        for name in names:
            out.add(name, True, frame, node.lineno, inside, not maybe, True)

    def _assign(self, node: nodes.Node, frame: Frame, at: tuple[Trace, Edge, tuple[Edge, ...]], maybe: bool) -> None:
        if isinstance(node, nodes.Assign):
            self._node(node.node, frame, at, maybe)
        else:
            self._body([*([node.filter] if node.filter else []), *node.body], Frame("set", frame), at, False)
        self._node(node.target, frame, at, maybe)

    def _scoped(self, node: nodes.Node, frame: Frame, at: tuple[Trace, Edge, tuple[Edge, ...]], maybe: bool) -> None:
        """새 범위를 만드는 문."""
        out, _, inside = at
        inner = Frame(type(node).__name__, frame, bool(getattr(node, "recursive", False)))
        if isinstance(node, nodes.For):
            self._node(node.iter, frame, at, maybe)
            self._body([node.target, *([node.test] if node.test else []), *node.body], inner, at, False)
            self._body(node.else_, Frame("else", frame), at, False)
            return
        if isinstance(node, nodes.With):
            self._body(node.values, frame, at, maybe)
            self._body([*node.targets, *node.body], inner, at, False)
            return
        if isinstance(node, nodes.Block):
            out.odd.append((f"block {node.name}", inside))
            if node.scoped:
                for each in frame.up():
                    each.looping = True
        elif isinstance(node, nodes.CallBlock):
            self._node(node.call, frame, at, maybe)
        elif isinstance(node, nodes.FilterBlock):
            self._node(node.filter, inner, at, False)
        self._body([*getattr(node, "args", ()), *getattr(node, "defaults", ()), *node.body], inner, at, False)
        if isinstance(node, nodes.Macro):
            out.add(node.name, True, frame, node.lineno, inside, not maybe, True)


_SCOPED = (nodes.For, nodes.Macro, nodes.CallBlock, nodes.With, nodes.FilterBlock, nodes.Block, nodes.Scope, nodes.ScopedEvalContextModifier)


def _settled(uses: list[Use], at: int) -> bool:
    """이 자리에서 읽는 이름이 같은 파일 안에서 이미 조건 없이 정해졌는가."""
    frames = set(uses[at].frame.up())
    return any(use.stores and use.certain and use.name == uses[at].name and use.frame in frames for use in uses[:at])


def reasons(trace: Trace, edge: Edge, outside: Callable[[], frozenset[str]]) -> list[str]:
    """이 include 를 펼친 것과 펼치지 않은 것의 뜻이 달라지는 까닭. 없으면 뜻이 같다.

    Args:
        outside: 다른 템플릿이나 파이썬이 이 파일에서 꺼내 쓰는 이름을 찾는 함수. 필요할 때만 부른다.
    """
    here = trace.spots[edge]
    piece = [use for use in trace.uses if edge in use.inside]
    why = [f"조각에 {what} 이 들어 있음" for what, inside in trace.odd if edge in inside]
    if trace.extends and here.parent is None:
        why.append("extends 한 파일에서 block 바깥은 화면에 나오지 않는데, include 로 떼면 나올 수 있음")
    if any(frame.kind == "ScopedEvalContextModifier" for frame in here.up()):
        why.append("autoescape 범위 안은 include 한 파일까지 이어지지 않음")
    why += _given(piece, here)
    why += _loop(trace, piece, edge, here)
    why += _leaks(trace, piece, edge, here)
    if here.parent is None and (stored := {use.name for use in piece if use.stores and use.frame is here}):
        why += [f"조각에서 정한 {name} 을 다른 파일이 꺼내 씀" for name in sorted(stored & outside())]
    why += _early(trace, piece, here)
    return list(dict.fromkeys(why))


def _given(piece: list[Use], here: Frame) -> Iterator[str]:
    """매크로나 블록이 넣어 주는 이름을 조각이 쓰는가."""
    outer = set(here.up())
    for use in piece:
        own = any(frame.kind == "Macro" for frame in use.frame.up() if frame not in outer) and use.name not in ("super", "self")
        if use.name in GIVEN and not use.stores and not own:
            yield f"조각이 {use.name} 을 씀({use.line}번째 줄). 둘레의 매크로나 block 안에서만 통하는 이름임"


def _loop(trace: Trace, piece: list[Use], edge: Edge, here: Frame) -> Iterator[str]:
    """조각이 바깥 for 의 loop 를 쓰면, 뗀 뒤에도 그 for 안에 loop 라는 글자가 남아야 Jinja 가 loop 를 만든다."""
    outer = set(here.up())
    line = next((use.line for use in piece if use.name == "loop" and not use.stores
                 and not any(frame.kind == "For" for frame in use.frame.up() if frame not in outer)), 0)
    around = next((frame for frame in here.up() if frame.kind == "For"), None)
    if not line or around is None or around.looping:
        return
    left = any(use.name == "loop" and edge not in use.inside and around in _until_block(use.frame) for use in trace.uses)
    if not left:
        yield f"조각이 바깥 for 의 loop 를 씀({line}번째 줄). 떼고 나면 그 for 안에 loop 가 남지 않아 Jinja 가 loop 를 만들지 않음"


def _until_block(frame: Frame) -> Iterator[Frame]:
    for each in frame.up():
        if each.kind in ("Block", "부른 파일"):
            return
        yield each


def _leaks(trace: Trace, piece: list[Use], edge: Edge, here: Frame) -> Iterator[str]:
    """조각에서 정한 이름을 바깥이 읽는가."""
    stored = {use.name: use for use in piece if use.stores and use.frame is here}
    start = piece[0].at if piece else 0
    open_names = dict(stored)
    for at, use in enumerate(trace.uses):
        if edge in use.inside or here not in use.frame.up():
            continue
        in_block = here.parent is None and any(frame.kind == "Block" for frame in use.frame.up())
        if in_block and not use.stores:
            names = list(stored) if use.name == ANY else [use.name] if use.name in stored else []
        elif at < start:
            continue
        elif use.stores:
            if use.certain and use.frame is here:
                open_names.pop(use.name, None)
            continue
        else:
            names = list(open_names) if use.name == ANY else [use.name] if use.name in open_names else []
        for name in names:
            kind = "매크로" if stored[name].lasting else "이름"
            yield f"조각에서 정한 {kind} {name} 을 바깥에서 씀({stored[name].line}번째 줄에서 정하고 {use.line}번째 줄에서 씀)"


def _early(trace: Trace, piece: list[Use], here: Frame) -> Iterator[str]:
    """정하기 전에 안쪽 범위에서 먼저 읽는 이름. 그때 Jinja 가 주는 값이 include 로 떼면 달라질 수 있다."""
    for frame in here.up():
        for name in sorted({use.name for use in piece if trace.reaches(use, frame)}):
            stores = [use for use in trace.named[name] if use.stores and use.frame is frame]
            first = next((use.at for use in stores if use.certain), len(trace.uses))
            made = all(use.lasting for use in stores)
            if stores and any(use.at < first and _too_soon(trace, use, frame, made) for use in trace.named[name]):
                yield f"{name} 을 정하기 전에 for · macro 같은 안쪽 범위에서 먼저 읽음. 떼면 그 값이 달라질 수 있음"
        if frame.kind == "Block":
            return


def _too_soon(trace: Trace, use: Use, frame: Frame, made: bool) -> bool:
    """안쪽 범위에서 읽는 자리인가. 매크로끼리 뒤에 적은 매크로를 부르는 것(``made``)은 부를 때 이미 있으니 괜찮다."""
    if use.stores or use.frame is frame or not trace.reaches(use, frame):
        return False
    return not (made and any(each.kind == "Macro" for each in use.frame.up()))
