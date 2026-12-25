"""도는 코드가 옛 파일에 무엇을 묻고 무엇을 바꾸는지 찾는다. 시험은 세지 않는다."""
from __future__ import annotations

import ast
import re
from collections.abc import Callable, Container, Iterable, Iterator
from dataclasses import dataclass, field
from functools import cache

from tools.qa.code_eyes import python_files
from tools.qa.code_names import imported
from tools.qa.code_tree import FUNCTIONS, Module, Tree

ALL = "*"


def dotted_of(path: str) -> str:
    """파일 경로를 모듈 이름으로."""
    return path.removesuffix(".py").removesuffix("/__init__").replace("/", ".")


@dataclass
class Asked:
    """옛 파일 하나에 묻는 이름과, 실행 중에 바꿔 끼우는 이름. 값은 그렇게 하는 곳이다."""

    read: dict[str, str] = field(default_factory=dict)
    changed: dict[str, str] = field(default_factory=dict)


def callers(tree: Tree, olds: Iterable[str]) -> dict[str, Asked]:
    """옛 파일마다 다른 파일이 묻는 이름."""
    asked = {path: Asked() for path in olds}
    leaves = re.compile(r"\b(?:" + "|".join({re.escape(dotted_of(path).rpartition(".")[2]) for path in asked}) + r")\b")
    for file in python_files(tree.root):
        path = file.relative_to(tree.root).as_posix()
        if path in asked or path.startswith("tests/") or not leaves.search(tree.raw(path)):
            continue
        if module := tree.file(path):
            _Caller(tree, module, asked).look()
    return asked


class _Caller:
    """부르는 파일 하나."""

    def __init__(self, tree: Tree, module: Module, asked: dict[str, Asked]) -> None:
        self.tree, self.module, self.asked = tree, module, asked
        self.aliases: dict[str, Asked] = {}
        self.dotted = {dotted_of(path): found for path, found in asked.items()}

    def look(self) -> None:
        nodes = list(ast.walk(self.module.tree))
        for node in nodes:
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                self._import(node)
        for node in nodes:
            if isinstance(node, ast.Attribute):
                self._attribute(node)
            elif isinstance(node, ast.Call):
                self._call(node)
            elif isinstance(node, ast.Constant) and isinstance(node.value, str):
                self._text(node, node.value)

    def _note(self, found: dict[str, str], name: str, node: ast.AST) -> None:
        found.setdefault(name, f"{self.module.path}:{getattr(node, 'lineno', 0)}")

    def _import(self, node: ast.stmt) -> None:
        for name, source in imported(node, self.module.package).items():
            asked = self.asked.get(self.tree.path_of(source.module)) if source.name else None
            if asked:
                self._note(asked.read, source.name, node)
            whole = f"{source.module}.{source.name}" if source.name else source.loads
            if found := self.asked.get(self.tree.path_of(whole)):
                self.aliases[name if source.name or source.module == whole else whole] = found

    def _attribute(self, node: ast.Attribute) -> None:
        if asked := self.aliases.get(ast.unparse(node.value)):
            self._note(asked.read if isinstance(node.ctx, ast.Load) else asked.changed, node.attr, node)

    def _call(self, node: ast.Call) -> None:
        verb = ast.unparse(node.func)
        if verb not in ("getattr", "setattr", "delattr") or len(node.args) < 2 or not isinstance(node.args[1], ast.Constant):
            return
        if asked := self.aliases.get(ast.unparse(node.args[0])):
            self._note(asked.read if verb == "getattr" else asked.changed, str(node.args[1].value), node)

    def _text(self, node: ast.Constant, text: str) -> None:
        """대기열 이름 ``"모듈.함수"`` 처럼 글자로 적은 것."""
        module, _, name = text.replace(":", ".").rpartition(".")
        if name.isidentifier() and (asked := self.dotted.get(module)):
            self._note(asked.read, name, node)


@cache
def loaded_with(tree: Tree, path: str) -> set[str]:
    """이 파일을 읽을 때 함께 읽히는 파일. 함수 안의 import 와 타입 검사 때만 읽는 것은 뺀다."""
    module = tree.file(path)
    names = {dotted_of(path)} | ({name for node in _run_on_load(module) for name in _modules(node, module)} if module else set())
    folders = {".".join(name.split(".")[:end]) for name in names for end in range(1, name.count(".") + 2)}
    return {found for name in folders if (found := tree.path_of(name))} - {path}


def load_way(start: str, goals: Container[str], loads: Callable[[str], Iterable[str]]) -> list[str]:
    """``start`` 를 읽을 때 ``goals`` 가운데 하나까지 이어지는 가장 짧은 길. 없으면 빈 목록. ``loads`` 는 파일이 읽는 파일을 준다."""
    ways, waiting = {start: [start]}, [start]
    while waiting:
        here = waiting.pop(0)
        if here in goals:
            return ways[here]
        for path in sorted(set(loads(here)) - ways.keys()):
            ways[path] = [*ways[here], path]
            waiting.append(path)
    return []


def _run_on_load(module: Module) -> Iterator[ast.stmt]:
    waiting: list[ast.AST] = list(module.tree.body)
    while waiting:
        node = waiting.pop()
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            yield node
        elif not isinstance(node, FUNCTIONS) and not (isinstance(node, ast.If) and ast.unparse(node.test).endswith("TYPE_CHECKING")):
            waiting += ast.iter_child_nodes(node)


def _modules(node: ast.stmt, module: Module) -> Iterator[str]:
    for source in imported(node, module.package).values():
        yield f"{source.module}.{source.name}" if source.name else source.loads
