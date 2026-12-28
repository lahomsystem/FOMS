"""옛 파일을 얇게 바꾸기 전에, 지금 있는 시험을 한 줄도 고치지 않고 새 코드로 돌리는 pytest 플러그인.

    FOMS_MOVED_IN_PLACE=notify,tools/qa/moves/naver/constants.json python -m pytest -p tests.support.moved_in_place <시험 …>

``FOMS_MOVED_IN_PLACE`` 에는 구역 이름(tools/qa/moves 아래 폴더)이나 표의 경로를 쉼표로 이어 적는다. 표의 앞 표(after)는 적지 않아도 함께 단다.
옛 파일을 이미 얇게 바꿨으면 ``FOMS_MOVED_OLD_CODE`` 에 바꾸기 전 커밋을 적는다. 옛 코드가 무슨 이름을 썼는지 거기서 읽는다.

하는 일
    옛 이름을 부르면 새 자리의 것이 온다. 옛 파일의 옮긴 줄은 아예 읽지 않으므로, 못 옮긴 이름이 있으면 바로 드러난다.
    시험이 옛 파일의 이름을 가짜로 바꾸면, 그 이름을 찾는 새 파일 모두에 함께 끼우고 함께 되돌린다.
    새 코드 어디에서도 그 이름을 찾지 않으면 시험을 실패시킨다. 가짜를 끼운 줄 알았는데 진짜가 도는 일을 막는다.
    그래도 괜찮은 이름은 표 옆의 exceptions.tsv 에 까닭과 함께 적는다(꼴은 tools/qa/moved_tables.py).

    ``sys.modules`` 의 모듈을 통째로 가짜로 바꾼 시험도, 옮기면서 그 import 를 함수 밖으로 올려 가짜가 닿지 않으면 실패시킨다.

먹지 않는 곳: 시험이 따로 켜는 파이썬 프로그램.
"""
from __future__ import annotations

import ast
import importlib
import os
import sys
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass, field
from functools import cached_property, partial
from importlib.machinery import ModuleSpec, PathFinder
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from tools.qa.code_names import Import, uses_of
from tools.qa.code_tree import Module, Target, Tree, Unit
from tools.qa.move_table import Place, TableError
from tools.qa.moved_tables import NOT_NEEDED, MovedTables, read_tables
from tools.qa.old_callers import dotted_of
from tools.qa.old_loggers import is_logger, same_logger

TABLES, OLD_CODE = "FOMS_MOVED_IN_PLACE", "FOMS_MOVED_OLD_CODE"


@dataclass(frozen=True)
class Wanted:
    """새 파일들에서 찾을 이름 하나.

    Attributes:
        files: 찾아볼 새 파일.
        targets: 이 가운데 하나를 가리키면 같은 이름이다.
        names: 가리키는 것이 달라졌어도 같은 것으로 볼 이름. 불러오는 곳을 바꾼 get_db 같은 것이다.
    """

    files: frozenset[str]
    targets: frozenset[Target]
    names: frozenset[str]


@dataclass(frozen=True)
class Spot:
    """가짜를 끼울 자리. ``used`` 는 그 파일의 코드가 정말 그 이름을 찾는지."""

    path: str
    name: str
    used: bool = True


class NewCode:
    """표와 옛 코드 · 새 코드 한 벌."""

    def __init__(self, moved: MovedTables, old: Tree, new: Tree) -> None:
        self.table, self.not_needed = moved.table, moved.reasons[NOT_NEEDED]
        self.old, self.new = old, new

    @cached_property
    def by_hand(self) -> frozenset[str]:
        """표에 없는 구역 파일. 사람이 함수를 나누면서 새로 만든 것이다."""
        areas = {"/".join(path.split("/")[:3]) for path in self.table.about if path.startswith("foms/areas/")}
        files = {file.relative_to(self.new.root).as_posix() for area in areas for file in (self.new.root / area).rglob("*.py")}
        return frozenset(files - self.table.about.keys())

    def targets(self, source: Import) -> frozenset[Target]:
        """옛 코드의 import 가 가리키던 것과, 그것이 옮겨 간 자리. 로거는 새 파일마다 둔 것까지다."""
        target = self.old.resolve(source)
        place = self.table.home(Place(target.place, target.name))
        return frozenset({target, *self._loggers(target)} | ({Target("unit", place.path, place.name)} if place else set()))

    def _loggers(self, target: Target) -> Iterator[Target]:
        """새 파일이 저마다 같은 이름으로 만든 로거."""
        before = self.old.file(target.place) if target.kind == "unit" else None
        if before and is_logger(before.units[target.name]):
            files = {new.path for place, new in self.table.moves.items() if place.path == target.place}
            for after in filter(None, map(self.new.file, files)):
                yield from (Target("unit", after.path, name) for name, unit in after.units.items()
                            if same_logger((before, before.units[target.name]), (after, unit)))

    def spots(self, wanted: Wanted) -> Iterator[Spot]:
        """새 파일에서 이 이름을 들고 있는 자리."""
        for module in filter(None, map(self.new.file, sorted(wanted.files | self.by_hand))):
            used = _looked_up(module)
            for name in module.units:
                here = Target("unit", module.path, name)
                if here in wanted.targets or (name in wanted.names and name in used):
                    yield Spot(module.path, name, name in used)
            for name, source in module.imports.items():
                if name in used and (name in wanted.names or self.new.resolve(source) in wanted.targets):
                    yield Spot(module.path, name)
            for source in _inner_imports(module.units.values()):
                if source.name in wanted.names or self.new.resolve(source) in wanted.targets:
                    yield Spot(self.new.path_of(source.module), source.name)


def _looked_up(module: Module) -> set[str]:
    """이 파일의 코드가 모듈에서 찾는 이름."""
    return uses_of(module.loose, module.package).names().union(*(unit.uses.names() for unit in module.units.values()))


def _inner_imports(units: Iterable[Unit]) -> set[Import]:
    """함수 안에서 가져오는 이름. 부를 때마다 그 모듈에서 새로 찾는다."""
    return {source for unit in units for source in unit.uses.outer.values() if source and source.name}


@dataclass(frozen=True)
class Early:
    """옛 코드는 부를 때마다 가져오는데, 새 코드는 파일을 읽을 때 한 번만 가져오는 이름."""

    old: Place
    path: str
    name: str
    source: Import

    def missed(self) -> bool:
        """시험이 모듈을 가짜로 바꿨는데 새 파일은 진짜를 들고 있다."""
        module, holder = sys.modules.get(dotted_of(self.path)), self.source.module
        if module is None or holder not in sys.modules:
            return False
        found = sys.modules[holder]
        now = getattr(found, self.source.name, None) if self.source.name else found
        return now is not vars(module).get(self.name)


@dataclass
class Watched:
    """바꿔 끼우는 것을 지켜볼 모듈 하나. 옛 파일이거나, 옮긴 함수가 안에서 import 하던 모듈이다.

    Attributes:
        homes: 옮긴 이름 → 새 자리.
        lent: 옮긴 함수가 안에서 가져다 쓰던 이름 → 그 함수들이 간 새 파일.
    """

    path: str
    code: NewCode
    homes: dict[str, Place] = field(default_factory=dict)
    lent: dict[str, set[str]] = field(default_factory=dict)

    @cached_property
    def module(self) -> Module:
        found = self.code.old.file(self.path)
        assert found  # 표와 import 를 풀 때 이미 읽은 파일이다
        return found

    @cached_property
    def thinned(self) -> bool:
        """작업 폴더의 옛 파일이 옛 코드와 다르다. 이미 얇게 바꾼 것이다."""
        now = self.code.new.file(self.path)
        return now is None or now.text != self.module.text

    @cached_property
    def rest(self) -> ast.Module:
        """옛 파일에서 옮긴 줄을 뺀 나머지. 나머지가 쓰는 옮긴 이름은 새 자리에서 가져온다."""
        units = {unit.names: unit for unit in self.module.units.values()}.values()
        gone = {node for unit in units if self.homes.keys() >= {*unit.names} for node in unit.nodes}
        body = [node for node in self.module.tree.body if node not in gone]
        uses = uses_of([node for node in body if not isinstance(node, (ast.Import, ast.ImportFrom))], self.module.package)
        brought: list[ast.stmt] = [
            ast.ImportFrom(dotted_of(home.path), [ast.alias(home.name, name)], 0, lineno=1, col_offset=0)
            for name, home in self.homes.items() if name in uses.names()]
        after_imports = max((at for at, node in enumerate(body, 1) if isinstance(node, (ast.Import, ast.ImportFrom))), default=0)
        at = after_imports if uses.early & self.homes.keys() else len(body)
        return ast.fix_missing_locations(ast.Module([*body[:at], *brought, *body[at:]], []))

    def wanted(self, name: str) -> Iterator[Wanted]:
        """옛 코드가 이 모듈에서 이 이름을 찾던 길마다 하나."""
        whole = Import(dotted_of(self.path), name)
        if self.homes:
            names = {name} if name not in self.homes else set()
            files = {place.path for place in self.homes.values()}
            yield Wanted(frozenset(files), self.code.targets(whole), frozenset(names))
        if name in self.lent:
            yield Wanted(frozenset(self.lent[name]), self.code.targets(whole), frozenset({name}))

    def spots(self, name: str) -> list[Spot]:
        """가짜를 끼울 자리 모두.

        Raises:
            pytest.fail.Exception: 옛 코드는 이 이름을 찾는데 새 코드는 어디에서도 찾지 않는다.
        """
        known = name in self.module.units or name in self.module.imports
        spots = [spot for wanted in self.wanted(name) for spot in self.code.spots(wanted)] if known else []
        mattered = name in self.lent or (self.homes and name in _looked_up(self.module))
        if mattered and not any(spot.used for spot in spots) and Place(self.path, name) not in self.code.not_needed:
            pytest.fail(f"가짜가 새 코드에 닿지 않습니다: {self.path}:{name} — 새 코드 어디에서도 이 이름을 찾지 않습니다. "
                        "상관없는 이름이면 표 옆의 exceptions.tsv 에 까닭을 적으십시오.")
        return spots


@dataclass
class Swap:
    """바꿔 끼운 이름 하나. 처음 보이던 값과, 자리마다 들어 있던 원래 값."""

    first: Any
    kept: list[tuple[dict[str, Any], str, Any]]

    def put(self, value: Any) -> None:
        for names, name, _ in self.kept:
            names[name] = value

    def back(self) -> None:
        for names, name, before in self.kept:
            names[name] = before


class WatchedModule(ModuleType):
    """이름을 바꾸면 새 모듈에도 함께 바꾸는 모듈."""

    def __getattr__(self, name: str) -> Any:
        for watched in _OF_MODULE.get(id(self), ()):
            if home := watched.homes.get(name):
                return getattr(importlib.import_module(dotted_of(home.path)), home.name)
            if name in watched.module.imports:
                source = watched.module.imports[name]
                whole = importlib.import_module(source.module)
                return getattr(whole, source.name) if source.name else whole
        raise AttributeError(f"module {self.__name__!r} has no attribute {name!r}")

    def __setattr__(self, name: str, value: Any) -> None:
        key = (id(self), name)
        if key in _SWAPS and value is _SWAPS[key].first:
            _SWAPS.pop(key).back()
            return
        if key not in _SWAPS:
            places = _places(self, name)
            if not places:
                super().__setattr__(name, value)
                return
            _SWAPS[key] = Swap(getattr(self, name), [(names, local, names[local]) for names, local in places])
        _SWAPS[key].put(value)

    def __delattr__(self, name: str) -> None:
        """``mock.patch`` 는 모듈에 없던 이름을 지워서 되돌린다."""
        if swap := _SWAPS.pop((id(self), name), None):
            swap.back()
        elif _places(self, name):
            pytest.fail(f"옮긴 이름을 지우는 시험은 새 코드로 돌리지 못합니다: {self.__name__}.{name}")
        else:
            super().__delattr__(name)


#: 모듈 → 그 모듈로 이어지는 옛 파일. 옛 파일 여럿이 새 파일 하나로 갔으면 여럿이다.
_OF_MODULE: dict[int, list[Watched]] = {}
_SWAPS: dict[tuple[int, str], Swap] = {}
_EARLY: set[Early] = set()


def _places(module: ModuleType, name: str) -> list[tuple[dict[str, Any], str]]:
    """가짜를 끼울 자리: (모듈의 이름표, 이름). 옮긴 것과 상관없는 이름이면 비어 있다."""
    spots = [spot for watched in _OF_MODULE[id(module)] for spot in watched.spots(name)]
    found = {(spot.path, spot.name): (vars(importlib.import_module(dotted_of(spot.path))), spot.name) for spot in spots}
    places = [place for place in found.values() if place[0] is not vars(module)]
    return [(vars(module), name), *places] if places and name in vars(module) else places


class Finder:
    """지켜볼 모듈이 처음 불릴 때 끼어든다. 미리 부르면 시험용 DB 주소를 정하기 전에 앱이 켜진다."""

    def __init__(self, watched: dict[str, Watched]) -> None:
        self.watched = watched

    def find_spec(self, name: str, path: Any = None, target: ModuleType | None = None) -> ModuleSpec | None:
        spec = PathFinder.find_spec(name, path, target) if name in self.watched else None
        if spec and spec.loader:
            run = partial(_run, self.watched[name], spec.loader.exec_module)
            setattr(spec.loader, "exec_module", run)
        return spec


def _run(watched: Watched, read: Callable[[ModuleType], None], module: ModuleType) -> None:
    if watched.homes and not watched.thinned:
        exec(compile(watched.rest, str(module.__file__), "exec"), vars(module))
    else:
        read(module)
    real = sys.modules[module.__name__]
    if real is module:
        for name in {name for unit in watched.module.units.values() for name in unit.uses.rebound} & watched.homes.keys():
            vars(real).pop(name, None)
    _OF_MODULE.setdefault(id(real), []).append(watched)
    real.__class__ = WatchedModule


def watch(code: NewCode) -> dict[str, Watched]:
    """지켜볼 모듈: 옛 파일과, 옮긴 함수가 안에서 import 하던 우리 모듈."""
    found: dict[str, Watched] = {}
    for before, after in code.table.moves.items():
        found.setdefault(before.path, Watched(before.path, code)).homes[before.name] = after
    for before, after in code.table.moves.items():
        for source in _inner_imports([found[before.path].module.units[before.name]]):
            if path := code.old.path_of(source.module):
                found.setdefault(path, Watched(path, code)).lent.setdefault(source.name, set()).add(after.path)
    return {dotted_of(path): watched for path, watched in found.items()}


def early_imports(code: NewCode) -> set[Early]:
    """함수 안에 있던 import 가 파일 위로 올라간 것."""
    found = set()
    for before, after in code.table.moves.items():
        old, new = code.old.file(before.path), code.new.file(after.path)
        for node, source in old.units[before.name].uses.outer.items() if old and new else ():
            now = new.imports.get(node.id)
            if source and now and (now.module, now.name) == (source.module, source.name) and before not in code.not_needed:
                found.add(Early(before, after.path, node.id, source))
    return found


def install(root: Path, paths: Iterable[Path], commit: str = "") -> dict[str, Watched]:
    """옛 이름에 새 코드를 단다.

    Raises:
        TableError: 표가 틀렸다.
        LookupError: 옛 코드가 있는 커밋을 읽지 못했거나, 옛 모듈이 벌써 불렸다.
    """
    new = Tree(root)
    old = Tree(root, commit) if commit else new
    code = NewCode(read_tables(paths, old, with_before=True), old, new)
    watched = watch(code)
    if early := sorted(watched.keys() & sys.modules.keys()):
        raise LookupError(f"새 코드를 달기 전에 벌써 불린 모듈이 있습니다: {', '.join(early)}")
    sys.meta_path.insert(0, Finder(watched))
    _EARLY.update(early_imports(code))
    return watched


def pytest_load_initial_conftests(early_config: pytest.Config) -> None:
    """conftest 가 앱을 부르기 전에 건다."""
    asked = [part.strip() for part in os.environ.get(TABLES, "").split(",") if part.strip()]
    root = early_config.rootpath
    paths = [root / part if (root / part).exists() else root / "tools" / "qa" / "moves" / part for part in asked]
    try:
        install(root, paths, os.environ.get(OLD_CODE, ""))
    except (TableError, LookupError) as err:
        raise pytest.UsageError(f"{TABLES}: {err}") from err


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_call() -> Iterator[None]:
    """시험이 끼운 가짜가 아직 남아 있을 때 본다. 이 뒤로는 pytest 가 되돌린다."""
    outcome = yield
    if missed := sorted({f"{early.old} — {early.source.module} 의 {early.source.name or early.name}" for early in _EARLY if early.missed()}):
        outcome.force_exception(pytest.fail.Exception(
            f"가짜로 바꾼 모듈이 새 코드에 닿지 않습니다: {', '.join(missed)}. 옛 코드처럼 함수 안에서 가져오게 하십시오.", pytrace=False))
