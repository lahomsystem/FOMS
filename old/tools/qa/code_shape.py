"""함수 · 클래스 · 상수 하나를 견줄 수 있는 글로 바꾼다.

바깥 이름은 모두 같은 표시로 바꾸고, 그 이름이 끝내 가리키는 것을 따로 모은다. 그래서 import 하는 꼴이나 붙인 이름이 달라도 견줄 수 있고,
이름은 같은데 다른 것을 부르는 것도 드러난다.
"""
from __future__ import annotations

import ast
import builtins
import io
import tokenize
from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Any

from tools.qa.code_names import FUNCTIONS, Import, full_name
from tools.qa.code_tree import OWN_PLACE, Module, Target, Tree, Unit

_MARK = "§"


@dataclass(frozen=True)
class Ref:
    """토막이 쓰는 바깥 이름 하나.

    Attributes:
        text: 코드에 적힌 이름.
        asked: import 한 줄에 적힌 온전한 이름. 다시 내보내는 파일을 따라가기 전이다.
        target: 끝내 가리키는 것.
    """

    text: str
    asked: str
    target: Target


@dataclass
class Shape:
    """토막 하나의 모양. ``refs`` 는 이름이 나온 차례대로다."""

    text: str = ""
    refs: list[Ref] = field(default_factory=list)


def source_of(module: Module, unit: Unit) -> str:
    """원문 그대로. 데코레이터와 바로 위 주석까지 들어 있다."""
    spans = dict.fromkeys(module.span(node) for node in unit.nodes)
    return "".join("".join(module.lines[start - 1: end]) for start, end in spans)


def comments(text: str) -> list[str]:
    """주석만 차례대로."""
    return [token.string for token in tokenize.generate_tokens(io.StringIO(text).readline) if token.type == tokenize.COMMENT]


def decorator_name(node: ast.expr) -> str:
    """``@bp.route("/")`` 의 ``bp.route``."""
    return ast.unparse(node.func if isinstance(node, ast.Call) else node)


class _Dump:
    def __init__(self, tree: Tree, module: Module, unit: Unit, loose: bool, dropped: tuple[str, ...]) -> None:
        self.tree, self.module, self.unit, self.loose, self.dropped = tree, module, unit, loose, dropped
        self.refs: list[Ref] = []
        self.fields = {line for node in unit.nodes for part in ast.walk(node) if isinstance(part, ast.ClassDef) for line in part.body}

    def ref(self, node: ast.AST) -> Ref | None:
        """바깥 이름이면 그것이 가리키는 것. 모듈의 속성은 끝까지 따라간다."""
        if isinstance(node, ast.Name) and node in self.unit.uses.outer:
            return self._named(node.id, self.unit.uses.outer[node])
        base = self.ref(node.value) if isinstance(node, ast.Attribute) else None
        target = self.tree.attribute(base.target, node.attr) if base else None
        return Ref(f"{base.text}.{node.attr}", f"{base.asked}.{node.attr}", target) if base and target else None

    def _named(self, name: str, source: Import | None) -> Ref:
        source = source or (None if name in self.module.units else self.module.imports.get(name))
        if source:
            return Ref(name, f"{source.module}.{source.name}".removesuffix("."), self.tree.resolve(source))
        target = self.tree.named(self.module, name)
        if target is None:
            known = name in OWN_PLACE or hasattr(builtins, name)
            target = Target("outside", f"builtins.{name}") if known else Target("unknown", name)
        return Ref(name, name, target)

    def value(self, value: Any) -> str:
        if isinstance(value, list):
            return "[" + ",".join(self.value(item) for item in value if item not in self.unit.uses.lazy) + "]"
        return self.node(value) if isinstance(value, ast.AST) else repr(value)

    def node(self, node: ast.AST) -> str:
        if ref := self.ref(node):
            self.refs.append(ref)
            return f"{_MARK}{type(node.ctx).__name__}"  # type: ignore[attr-defined]
        if isinstance(node, ast.Global):
            self.refs += [self._named(name, None) for name in sorted(node.names)]
            return f"Global{_MARK * len(node.names)}"
        kind = "Assign" if self._plain(node) else type(node).__name__
        return f"{kind}({','.join(f'{name}={self.value(part)}' for name, part in self._parts(node))})"

    def _plain(self, node: ast.AST) -> bool:
        """타입을 떼면 보통 대입과 같은 줄인가. 클래스의 칸은 타입이 뜻을 가질 수 있어 떼지 않는다."""
        return self.loose and isinstance(node, ast.AnnAssign) and node.value is not None and node not in self.fields

    def _parts(self, node: ast.AST) -> Iterator[tuple[str, Any]]:
        if self._plain(node):
            yield from (("targets", [node.target]), ("value", node.value))  # type: ignore[attr-defined]
            return
        top = node in self.unit.nodes
        for name, part in ast.iter_fields(node):
            if name in ("type_comment", "kind") or (self.loose and self._is_note(node, name)):
                continue
            if top and name == "name":
                part = _MARK
            elif top and name == "decorator_list":
                part = [d for d in part if decorator_name(d) not in self.dropped]
            elif name == "body" and self.loose and isinstance(node, (*FUNCTIONS, ast.ClassDef)):
                part = without_doc(part)
            elif name in ("module", "level") and isinstance(node, ast.ImportFrom):
                part = full_name(node, self.unit.package) if name == "module" else 0
            yield name, part

    @staticmethod
    def _is_note(node: ast.AST, name: str) -> bool:
        return (name == "annotation" and isinstance(node, ast.arg)) or (name == "returns" and isinstance(node, FUNCTIONS))


def without_doc(body: list[ast.stmt]) -> list[ast.stmt]:
    """맨 앞의 설명글을 뺀 몸. 설명글뿐이면 ``pass`` 를 준다."""
    first = body[0]
    is_doc = isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(first.value.value, str)
    return (body[1:] or [ast.Pass()]) if is_doc else body


def shape_of(tree: Tree, module: Module, unit: Unit, loose: bool = False, dropped: tuple[str, ...] = ()) -> Shape:
    """토막의 모양. ``loose`` 면 설명글과 타입 표기를 떼고, ``dropped`` 의 데코레이터는 없는 것으로 본다."""
    dump = _Dump(tree, module, unit, loose, dropped)
    text = "\n".join(dump.node(node) for node in unit.nodes)
    return Shape(text, dump.refs)
