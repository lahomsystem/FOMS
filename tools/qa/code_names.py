"""파이썬 코드 한 토막이 바깥에서 가져다 쓰는 이름을 찾는다.

옮기는 도구(move_code.py)는 이것으로 새 파일에 필요한 import 를 만들고, 견주는 도구(same_code.py)는 두 함수가 같은 것을 부르는지 본다.
지역 변수 · 인자처럼 토막 안에서 만든 이름은 빼고, 함수 안에서 import 한 이름은 어디서 온 것인지 함께 적는다.
"""
from __future__ import annotations

import ast
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from typing import Any

FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef)
COMPREHENSIONS = (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)


@dataclass(frozen=True)
class Import:
    """import 한 이름 하나. ``name`` 이 비어 있으면 모듈을 통째로 부른 것이다.

    Attributes:
        loads: ``import a.b`` 처럼 a 라는 이름으로 a.b 까지 읽어 오는 줄의 온전한 이름.
        typing_only: 타입 검사 때만 읽는 import 인가.
    """

    module: str
    name: str = ""
    loads: str = ""
    typing_only: bool = False


@dataclass
class Uses:
    """토막 하나가 쓰는 이름.

    Attributes:
        outer: 바깥 이름을 쓰는 자리. 값은 함수 안에서 import 했으면 그 import, 모듈의 이름이면 None.
        quoted: 따옴표로 적은 타입 안의 이름.
        early: 부를 때가 아니라 파일을 읽을 때 바로 쓰는 이름.
        rebound: ``global`` 로 고쳐 쓰는 이름.
        lazy: 함수 안의 import 줄 가운데 파일 위로 올려도 이름이 가리키는 것이 달라지지 않는 것.
    """

    outer: dict[ast.Name, Import | None] = field(default_factory=dict)
    quoted: set[str] = field(default_factory=set)
    early: set[str] = field(default_factory=set)
    rebound: set[str] = field(default_factory=set)
    lazy: dict[ast.stmt, dict[str, Import]] = field(default_factory=dict)

    def names(self) -> set[str]:
        """모듈에서 찾아야 하는 이름."""
        return {node.id for node, source in self.outer.items() if source is None} | self.rebound


def imported(node: ast.stmt, package: str, typing_only: bool = False) -> dict[str, Import]:
    """import 한 줄이 만드는 이름. ``package`` 는 점으로 시작하는 import 를 풀 때 쓰는 이 파일의 패키지."""
    if isinstance(node, ast.Import):
        return {a.asname or a.name.partition(".")[0]: Import(a.name if a.asname else a.name.partition(".")[0], loads=a.name, typing_only=typing_only)
                for a in node.names}
    if isinstance(node, ast.ImportFrom):
        source = full_name(node, package)
        return {a.asname or a.name: Import(source, a.name, typing_only=typing_only) for a in node.names}
    return {}


def full_name(node: ast.ImportFrom, package: str) -> str:
    """``from .x import y`` 의 x 를 온전한 모듈 이름으로."""
    if not node.level:
        return node.module or ""
    parts = package.split(".")
    base = parts[: len(parts) - node.level + 1]
    return ".".join([*base, *([node.module] if node.module else [])])


def _own_names(node: ast.AST) -> Iterator[str]:
    """이 줄이 스스로 만드는 이름. import 는 빼고 본다."""
    if isinstance(node, (*FUNCTIONS, ast.ClassDef)):
        yield node.name
    elif isinstance(node, ast.Name) and not isinstance(node.ctx, ast.Load):
        yield node.id
    elif isinstance(node, (ast.ExceptHandler, ast.MatchAs, ast.MatchStar)) and node.name:
        yield node.name
    elif isinstance(node, ast.MatchMapping) and node.rest:
        yield node.rest


def bound(nodes: Iterable[ast.AST]) -> Iterator[tuple[str, ast.AST]]:
    """이 줄들이 같은 자리에 만드는 이름과 만든 줄. 안쪽 함수 속은 보지 않는다."""
    for node in nodes:
        if isinstance(node, COMPREHENSIONS):
            yield from ((n.target.id, n) for n in ast.walk(node) if isinstance(n, ast.NamedExpr))
            continue
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            yield from ((name, node) for name in imported(node, "."))
            continue
        yield from ((name, node) for name in _own_names(node))
        if not isinstance(node, (*FUNCTIONS, ast.ClassDef, ast.Lambda)):
            yield from bound(ast.iter_child_nodes(node))


@dataclass
class _Scope:
    """이름을 찾는 한 겹. 값이 None 이면 토막 안에서 만든 이름이다."""

    names: dict[str, Import | None]
    of_class: bool = False
    outside: set[str] = field(default_factory=set)


class _Finder(ast.NodeVisitor):
    def __init__(self, package: str) -> None:
        self.package = package
        self.uses = Uses()
        self.scopes: list[_Scope] = []
        self.depth = 0
        self.in_type = False

    def _found(self, name: str) -> tuple[bool, Import | None]:
        """(토막 안에서 만든 이름인가, 함수 안에서 import 했으면 그 import)."""
        for back, scope in enumerate(reversed(self.scopes)):
            if name in scope.outside:
                break
            if name in scope.names and (back == 0 or not scope.of_class):
                return scope.names[name] is None, scope.names[name]
        return False, None

    def visit_Name(self, node: ast.Name) -> None:
        inside, source = self._found(node.id)
        if inside:
            return
        self.uses.outer[node] = source
        if not self.depth and not self.in_type and source is None:
            self.uses.early.add(node.id)

    def visit_Global(self, node: ast.Global) -> None:
        self.uses.rebound.update(node.names)

    def _scope_of(self, body: list[ast.AST], given: Iterable[str]) -> _Scope:
        """함수 한 겹. import 로만 만든 이름은 토막 안에서 만든 이름과 나눠 둔다."""
        made: dict[str, list[ast.AST]] = {name: [ast.Pass()] for name in given}
        for name, node in bound(body):
            made.setdefault(name, []).append(node)
        inside = [n for stmt in body for n in _same_scope(stmt)]
        outside = {name for n in inside if isinstance(n, (ast.Global, ast.Nonlocal)) for name in n.names}
        lazy = {}
        for stmt in _loose_imports(body):
            brought = imported(stmt, self.package)
            if "*" not in brought and all(made[name] == [stmt] for name in brought) and not outside & brought.keys():
                self.uses.lazy[stmt] = brought
                lazy |= brought
        lost = {name for n in inside if isinstance(n, ast.Nonlocal) for name in n.names}
        return _Scope({name: lazy.get(name) for name in made if name not in outside}, outside=outside - lost)

    def _function(self, node: Any, body: list[ast.AST]) -> None:
        every = [*node.args.posonlyargs, *node.args.args, *node.args.kwonlyargs, *filter(None, (node.args.vararg, node.args.kwarg))]
        for value in [*getattr(node, "decorator_list", []), *node.args.defaults, *filter(None, node.args.kw_defaults)]:
            self.visit(value)
        for hint in filter(None, [*(a.annotation for a in every), getattr(node, "returns", None)]):
            self._type(hint)
        self.scopes.append(self._scope_of(body, [a.arg for a in every] + [t.name for t in getattr(node, "type_params", [])]))
        self.depth += 1
        for stmt in body:
            self.visit(stmt)
        self.depth -= 1
        self.scopes.pop()

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self._function(node, list(node.body))

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        self._function(node, list(node.body))

    def visit_Lambda(self, node: ast.Lambda) -> None:
        self._function(node, [node.body])

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        for value in [*node.decorator_list, *node.bases, *(k.value for k in node.keywords)]:
            self.visit(value)
        self.scopes.append(_Scope({name: None for name, _ in bound(node.body)}, of_class=True))
        for stmt in node.body:
            self.visit(stmt)
        self.scopes.pop()

    def visit_AnnAssign(self, node: ast.AnnAssign) -> None:
        self._type(node.annotation)
        for part in filter(None, (node.target, node.value)):
            self.visit(part)

    def _type(self, hint: ast.expr) -> None:
        before, self.in_type = self.in_type, True
        self.visit(hint)
        self.in_type = before
        for text in (n.value for n in ast.walk(hint) if isinstance(n, ast.Constant) and isinstance(n.value, str)):
            self.uses.quoted |= _names_in_text(text)

    def _comprehension(self, node: Any) -> None:
        first, *rest = node.generators
        self.visit(first.iter)
        self.scopes.append(_Scope({name: None for g in node.generators for name, _ in bound([g.target])}))
        for part in [first.target, *first.ifs, *rest, *(getattr(node, a) for a in ("elt", "key", "value") if hasattr(node, a))]:
            self.visit(part)
        self.scopes.pop()

    visit_ListComp = visit_SetComp = visit_DictComp = visit_GeneratorExp = _comprehension


def _names_in_text(text: str) -> set[str]:
    try:
        return {n.id for n in ast.walk(ast.parse(text, mode="eval")) if isinstance(n, ast.Name)}
    except (SyntaxError, ValueError):
        return set()


def _same_scope(node: ast.AST) -> Iterator[ast.AST]:
    """이 줄과 그 속. 안쪽 함수 · 클래스 속은 뺀다."""
    yield node
    if not isinstance(node, (*FUNCTIONS, ast.ClassDef, ast.Lambda)):
        for child in ast.iter_child_nodes(node):
            yield from _same_scope(child)


def _loose_imports(body: Iterable[ast.AST]) -> Iterator[ast.stmt]:
    """함수 안의 import 줄. try 속의 것은 실패를 다루는 것이라 빼고, 하나뿐인 줄은 뺄 수 없어 남긴다."""
    lines = list(body)
    for node in lines:
        if isinstance(node, (ast.Import, ast.ImportFrom)) and len(lines) > 1:
            yield node
        elif isinstance(node, (ast.If, ast.For, ast.While, ast.With)):
            for part in ("body", "orelse"):
                yield from _loose_imports(getattr(node, part, []))


def uses_of(nodes: Iterable[ast.stmt], package: str = "") -> Uses:
    """모듈 맨 바깥에 있던 줄들이 쓰는 이름."""
    finder = _Finder(package)
    for node in nodes:
        finder.visit(node)
    return finder.uses
