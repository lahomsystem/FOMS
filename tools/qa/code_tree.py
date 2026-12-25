"""저장소의 파이썬 파일을 읽어, 이름 하나가 끝내 어느 파일의 무엇을 가리키는지 따라간다.

지금 폴더뿐 아니라 깃 커밋도 읽는다. 옛 코드를 지운 뒤에도 옛 커밋과 견줄 수 있다.
"""
from __future__ import annotations

import ast
import subprocess
from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path

from tools.qa.code_names import FUNCTIONS, Import, Uses, bound, imported, uses_of

#: 파일마다 값이 다른 이름. 자리를 옮기면 달라진다.
OWN_PLACE = ("__name__", "__file__", "__package__", "__spec__", "__path__")


@dataclass(frozen=True)
class Target:
    """이름이 끝내 가리키는 것.

    Attributes:
        kind: ``unit``(이 저장소의 함수 · 클래스 · 상수) · ``module``(이 저장소의 파일) · ``outside``(파이썬이나 설치한 패키지) · ``unknown``.
        place: unit 과 module 은 파일 경로, 나머지는 점으로 이은 이름.
    """

    kind: str
    place: str
    name: str = ""

    def __str__(self) -> str:
        return f"{self.place}:{self.name}" if self.name else self.place


@dataclass
class Unit:
    """파일 맨 바깥에서 이름을 만드는 줄. 함수 · 클래스 · 상수 하나."""

    path: str
    names: tuple[str, ...]
    nodes: list[ast.stmt]
    package: str

    @cached_property
    def uses(self) -> Uses:
        return uses_of(self.nodes, self.package)

    @property
    def kind(self) -> str:
        last = self.nodes[-1]
        return "함수" if isinstance(last, FUNCTIONS) else "클래스" if isinstance(last, ast.ClassDef) else "상수"


@dataclass
class Module:
    """파일 하나.

    Attributes:
        stars: ``from x import *`` 의 x.
        loose: 이름을 만들지 않고 파일을 읽을 때 도는 줄.
    """

    path: str
    text: str
    package: str
    tree: ast.Module
    units: dict[str, Unit] = field(default_factory=dict)
    imports: dict[str, Import] = field(default_factory=dict)
    stars: list[str] = field(default_factory=list)
    loose: list[ast.stmt] = field(default_factory=list)

    @cached_property
    def lines(self) -> list[str]:
        """줄마다 줄 끝(\\n)을 붙인 글."""
        return [line + "\n" for line in self.text.split("\n")]

    def span(self, node: ast.stmt) -> tuple[int, int]:
        """이 줄의 원문이 차지하는 줄 번호(처음, 끝). 데코레이터와 바로 위에 붙은 주석까지 넣는다."""
        start = min([node.lineno, *(d.lineno for d in getattr(node, "decorator_list", []))])
        while start > 1 and self.lines[start - 2].startswith("#"):
            start -= 1
        return start, node.end_lineno or node.lineno


def _typing_only(node: ast.stmt) -> bool:
    """``if TYPE_CHECKING:`` 아래에 import 만 있는 줄인가."""
    return (isinstance(node, ast.If) and not node.orelse and ast.unparse(node.test).endswith("TYPE_CHECKING")
            and all(isinstance(line, (ast.Import, ast.ImportFrom)) for line in node.body))


def read_module(path: str, text: str) -> Module:
    """파일의 글을 이름마다 나눈다."""
    tree = ast.parse(text, path)
    module = Module(path, text, path.rpartition("/")[0].replace("/", "."), tree)
    for node in tree.body:
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            _take_import(module, node, False)
        elif _typing_only(node):
            for line in node.body:
                _take_import(module, line, True)
        elif not (isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant)):
            _take_unit(module, node)
    return module


def _take_import(module: Module, node: ast.stmt, typing_only: bool) -> None:
    names = imported(node, module.package, typing_only)
    if star := names.pop("*", None):
        module.stars.append(star.module)
    module.imports |= names


def _take_unit(module: Module, node: ast.stmt) -> None:
    names = tuple(dict.fromkeys(name for name, _ in bound([node])))
    if not names:
        module.loose.append(node)
    for name in names:
        if name in module.units:
            module.units[name].nodes.append(node)
        else:
            module.units[name] = Unit(module.path, names, [node], module.package)


class Tree:
    """저장소 한 벌. ``commit`` 을 주면 그 커밋의 파일을 읽는다."""

    def __init__(self, root: Path, commit: str = "") -> None:
        self.root, self.commit = root, commit
        self._modules: dict[str, Module | None] = {}
        self._paths: dict[str, str] = {}
        self._listed = frozenset(self._git("ls-tree", "-r", "--name-only", "-z", commit).split("\0")) if commit else frozenset()

    def _git(self, *args: str) -> str:
        done = subprocess.run(["git", "-C", str(self.root), *args], capture_output=True, check=False)
        if done.returncode:
            raise LookupError(f"깃에서 읽지 못했습니다: {done.stderr.decode('utf-8', 'replace').strip()}")
        return done.stdout.decode("utf-8")

    def has(self, path: str) -> bool:
        return path in self._listed if self.commit else (self.root / path).is_file()

    def raw(self, path: str) -> str:
        """줄 끝까지 원문 그대로."""
        return self._git("show", f"{self.commit}:{path}") if self.commit else (self.root / path).read_bytes().decode("utf-8")

    def file(self, path: str) -> Module | None:
        """경로로 찾은 파일. 없으면 None."""
        if path not in self._modules:
            text = self.raw(path).removeprefix("\ufeff").replace("\r\n", "\n") if self.has(path) else None
            self._modules[path] = None if text is None else read_module(path, text)
        return self._modules[path]

    @property
    def opened(self) -> list[str]:
        """지금까지 읽은 파일."""
        return [path for path, module in self._modules.items() if module]

    def path_of(self, dotted: str) -> str:
        """모듈 이름의 파일 경로. 이 저장소에 없으면 빈 글."""
        if dotted not in self._paths:
            base = dotted.replace(".", "/")
            self._paths[dotted] = next((p for p in (f"{base}/__init__.py", f"{base}.py") if self.has(p)), "") if dotted else ""
        return self._paths[dotted]

    def resolve(self, source: Import, seen: frozenset[Import] = frozenset()) -> Target:
        """import 한 이름을 다시 내보내는 파일을 지나 만든 자리까지 따라간다."""
        dotted = f"{source.module}.{source.name}" if source.name else source.module
        path = self.path_of(source.module)
        if not source.name:
            return Target("module", path) if path else Target("outside", dotted)
        if source in seen:
            return Target("unknown", dotted)
        found = self._in_file(path, source.name, seen | {source}) if path else None
        if found:
            return found
        if inner := self.path_of(dotted):
            return Target("module", inner)
        return Target("unknown" if path else "outside", dotted)

    def _in_file(self, path: str, name: str, seen: frozenset[Import]) -> Target | None:
        module = self.file(path)
        if module is None:
            return None
        if name in module.units:
            return Target("unit", path, name)
        if name in module.imports:
            return self.resolve(module.imports[name], seen)
        for star in module.stars:
            target = self.resolve(Import(star, name), seen)
            if target.kind != "unknown":
                return target
        return None

    def named(self, module: Module, name: str) -> Target | None:
        """이 파일에서 이 이름이 가리키는 것. 파일에 없는 이름(파이썬 기본 이름 등)이면 None."""
        return self._in_file(module.path, name, frozenset())

    def attribute(self, base: Target, name: str) -> Target | None:
        """``base.name`` 이 가리키는 것. base 가 함수나 상수면 None."""
        if base.kind == "outside":
            return Target("outside", f"{base.place}.{name}")
        if base.kind != "module":
            return None
        dotted = base.place.removesuffix(".py").removesuffix("/__init__").replace("/", ".")
        return self.resolve(Import(dotted, name))
