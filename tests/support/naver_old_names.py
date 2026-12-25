"""네이버 시험을 한 줄도 고치지 않고 새 코드로 돌린다. 옛 모듈의 이름에 새 코드를 달아 준다.

부르는 자리는 ``tests/services/integrations/conftest.py`` 의 한 줄뿐이다. ``FOMS_NEW_AREAS`` 에 네이버 스위치
(naver · naver_desk · naver_act · naver_dock)가 하나라도 있을 때만 움직이고, 없으면 아무것도 하지 않는다. ::

    FOMS_NEW_AREAS=naver,naver_desk,naver_act,naver_dock FOMS_NEW_AREAS_PARTIAL=1 \\
        python -m pytest -q -n 2 tests/services/integrations tests/domains/test_naver_candidate_phone_axis.py

끝에 "새 네이버 코드로 돌림" 줄이 보여야 새 코드를 단 것이다. 다른 폴더의 시험만 돌리면 달리지 않으니 그 폴더의 시험을 하나 이상 함께 준다.

하는 일은 넷이다.

1. ``tools/qa/moves/naver/R18-whole.json`` 에 적힌 옛 이름마다 새 코드를 달고, 옛 함수를 이미 가져다 둔 다른 모듈도 새것으로 바꾼다.
2. 시험이 옛 모듈의 이름을 가짜로 바꾸면 그 이름을 읽는 새 모듈에도 같은 가짜를 넣고, 시험이 되돌리면 함께 되돌린다.
   옛 함수가 부를 때마다 불러오던 이름(예: 대기열에 넣는 함수)은 원래 모듈에서 바꿔도 새 모듈에 넣는다.
3. ``inspect.getsource(옛 모듈)`` 은 그 모듈에서 나온 새 파일들의 글을 준다.
4. 시험이 새 네이버 함수를 정말 불렀는지 세어 끝에 적는다. 스위치를 켠 구역의 옛 함수가 하나라도 돌면 그 시험은 실패한다.

새 코드의 이름이나 자리를 바꿨을 때:

- 함수를 다른 파일로 옮기거나, 이름 앞 밑줄을 떼거나, 새 파일로 나눈 것은 스스로 찾는다. 고칠 것이 없다.
- 이름을 아주 바꿨으면 그 구역의 표(``tests/support/<스위치>_paths.py``) ``_CODE`` 에 한 줄 적는다.
  ``"아무 이름": ("옛 모듈:이름", "새 모듈:이름")``. 일부러 없앤 이름은 새 자리를 ``""`` 로 둔다(옛 값이 그대로 남는다).
- 가짜를 넣을 자리를 못 찾으면 시험이 ``NewPlaceMissingError`` 로 멈춘다. 그때는 ``_PATCHES`` 에 같은 꼴로 적는다.
  옛 이름 하나를 새 모듈 여럿이 읽으면 줄을 여럿 적는다.
"""
from __future__ import annotations

import ast
import importlib
import importlib.util
import inspect
import json
import logging
import os
import pkgutil
import sys
from collections import Counter, defaultdict
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from pathlib import Path
from types import CodeType, ModuleType
from typing import Any, NamedTuple

import pytest

from tests.support import naver_act_paths, naver_desk_paths, naver_dock_paths, naver_paths
from tests.support.area_paths import AREAS_ENV, ROOT, NewPlaceMissingError

AREAS = ("naver", "naver_desk", "naver_act", "naver_dock")
MOVES = ROOT / "tools/qa/moves/naver/R18-whole.json"
HAND_TABLES = (naver_paths.TABLE, naver_desk_paths.TABLE, naver_act_paths.TABLE, naver_dock_paths.TABLE)
#: 시험마다 무엇이 돌았는지 JSON 으로 받아 보고 싶을 때 파일 경로를 적는 환경변수.
REPORT_ENV = "FOMS_NAVER_RAN"
#: 옛 함수를 이미 가져다 두었을 수 있는 모듈.
OUR_CODE = ("foms", "tests", "tools", "scripts", "app", "db", "models")
#: 값이 같으면 같은 물건으로 보이는 것. 물건으로 찾아 바꾸면 엉뚱한 이름까지 바뀐다.
PLAIN = (int, float, str, bytes, bool, type(None))
#: 옛 모듈에 그 이름이 없었다는 표시.
MISSING = object()


class Place(NamedTuple):
    """모듈 하나의 이름 하나."""

    module: str
    name: str

    def __str__(self) -> str:
        return f"{self.module}:{self.name}"


class LateImport(NamedTuple):
    """옛 함수가 부를 때마다 불러오던 이름."""

    source: Place
    known_as: str
    user: Place


@dataclass
class Swapped:
    """시험이 바꿔 둔 옛 이름 하나. 되돌릴 때 쓴다."""

    before: Any
    readers: list[tuple[ModuleType, str, Any]]


def areas_on() -> set[str]:
    """켜진 네이버 스위치."""
    return set(AREAS) & set(os.environ.get(AREAS_ENV, "").split(","))


def _place(text: str) -> Place:
    module, _, name = text.partition(":")
    return Place(module, name)


def _dotted(path: str) -> str:
    return path.removesuffix(".py").replace("/", ".")


def moved_places() -> dict[Place, Place]:
    """옮긴 표의 옛 자리 → 새 자리."""
    moves = json.loads(MOVES.read_text(encoding="utf-8"))["moves"]
    out = {}
    for path, part in moves.items():
        for line in part["from"]:
            old_path, _, names = line.partition(":")
            old_name, _, new_name = names.partition(" as ")
            out[Place(_dotted(old_path), old_name)] = Place(_dotted(path), new_name or old_name)
    return out


def late_imports(module: ModuleType) -> Iterator[LateImport]:
    """이 모듈의 함수들이 몸 안에서 불러오는 이름."""
    for top in ast.parse(Path(str(module.__file__)).read_text(encoding="utf-8")).body:
        if not isinstance(top, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        for node in ast.walk(top):
            if isinstance(node, ast.ImportFrom):
                source = importlib.util.resolve_name("." * node.level + (node.module or ""), module.__package__)
                for one in node.names:
                    yield LateImport(Place(source, one.name), one.asname or one.name, Place(module.__name__, top.name))


def _new_modules() -> dict[str, ModuleType]:
    """네 폴더의 모듈을 모두 불러온다."""
    out = {}
    for area in AREAS:
        package = importlib.import_module(f"foms.areas.{area}")
        for found in pkgutil.walk_packages(package.__path__, f"{package.__name__}."):
            out[found.name] = importlib.import_module(found.name)
    return out


class OldNames:
    """옛 모듈의 이름과 새 코드를 잇는다."""

    def __init__(self) -> None:
        moved = moved_places()
        self.old = {name: importlib.import_module(name) for name in dict.fromkeys(place.module for place in moved)}
        self.new = _new_modules()
        #: 새 코드를 달기 전에 옛 모듈마다 있던 이름. 가짜를 어디에 넣을지 가릴 때 쓴다.
        self.names = {name: set(vars(module)) for name, module in self.old.items()}
        self.late = [one for module in self.old.values() for one in late_imports(module)]
        #: 새 함수도 부를 때마다 불러오는 이름. 원래 모듈에 넣은 가짜가 저절로 먹는다.
        self.still_late = {one.source for module in self.new.values() for one in late_imports(module)}
        for one in self.late:
            self.names[one.user.module].add(one.known_as)
        self.places = self._find_places(moved)
        self.origins: dict[str, set[str]] = defaultdict(set)
        for old, new in self.places.items():
            self.origins[new.module].add(old.module)
        self.swapped: dict[Place, Swapped] = {}
        self.hand_readers: dict[Place, list[Place]] = defaultdict(list)
        for table in HAND_TABLES:
            for before, after in table.patches.values():
                self.hand_readers[_place(before)].append(_place(after))

    # --- 새 자리 찾기

    def _find_places(self, moved: dict[Place, Place]) -> dict[Place, Place]:
        """옛 이름마다 지금 새 코드가 있는 자리. 하나라도 못 찾으면 모두 적어 멈춘다."""
        hand = {_place(old): new for table in HAND_TABLES for old, new in table.code.values()}
        out, lost = {}, []
        for old, listed in moved.items():
            if old in hand and not hand[old]:
                continue
            now = _place(hand[old]) if old in hand else self._where_now(listed)
            if now and now.module in self.new and hasattr(self.new[now.module], now.name):
                out[old] = now
            else:
                lost.append(f"{old} -> {now or listed}")
        if lost:
            raise NewPlaceMissingError("새 자리를 찾지 못한 옛 이름이 있습니다. tests/support/<스위치>_paths.py 의 _CODE 에 적어 주세요.\n  "
                                       + "\n  ".join(lost))
        return out

    def _where_now(self, listed: Place) -> Place | None:
        """표에 적힌 자리에 없으면 밑줄을 뗀 이름과 다른 새 파일까지 찾아본다. 후보가 둘이면 고르지 않는다."""
        names = list(dict.fromkeys((listed.name, listed.name.lstrip("_"))))
        home = self.new.get(listed.module)
        for name in names:
            if home and name in vars(home):
                return Place(listed.module, name)
        for name in names:
            made = {Place(module, name) for module, code in self.new.items() if _made_here(code, name)}
            if made:
                return made.pop() if len(made) == 1 else None
        return None

    # --- 새 코드 달기

    def attach(self) -> None:
        """옛 이름에 새 코드를 달고, 옛 함수를 이미 쥔 모듈도 바꾼다. 그 뒤로 옛 모듈에 넣는 값은 새 모듈에도 들어간다."""
        instead = {}
        for old, new in self.places.items():
            before, after = getattr(self.old[old.module], old.name), getattr(self.new[new.module], new.name)
            setattr(self.old[old.module], old.name, after)
            if not isinstance(before, PLAIN) and before is not after:
                instead[id(before)] = (before, after)
        for name, module in list(sys.modules.items()):
            if name.partition(".")[0] in OUR_CODE and isinstance(module, ModuleType):
                for key, value in list(vars(module).items()):
                    if id(value) in instead:
                        setattr(module, key, instead[id(value)][1])
        self._join_loggers()
        relayed = set(self.old) | {one.source.module for one in self.late if one.source.module.partition(".")[0] in OUR_CODE}
        for name in relayed:
            importlib.import_module(name).__class__ = _relay_class(self)

    def _join_loggers(self) -> None:
        """옛 모듈의 로그 이름에 건 기준이 새 모듈에도 먹게 한다. 새 파일은 함수를 가장 많이 받은 옛 모듈 아래에 단다."""
        for name, module in self.new.items():
            came_from = Counter(old.module for old, new in self.places.items() if new.module == name)
            logger = getattr(module, "logger", None)
            # 옛 이름을 그대로 쓰는 로거는 이미 옛 기준을 따른다. 다시 달면 자기 자신을 부모로 두어 끝없이 돈다.
            if came_from and isinstance(logger, logging.Logger) and logger.name not in self.old:
                logger.parent = logging.getLogger(came_from.most_common(1)[0][0])

    # --- 가짜 넘기기

    def readers(self, target: Place) -> list[tuple[ModuleType, str]]:
        """옛 이름 하나를 바꿀 때 함께 바꿀 새 자리.

        옛 모듈에서 바꾸면 그 모듈의 함수들만 달라졌다. 그래서 그 모듈에서 나온 새 파일만 고른다. 표에 없는 새 파일처럼
        그 이름을 어디서 받았는지 다른 옛 모듈로 설명되지 않는 파일도 고른다.
        """
        if target in self.hand_readers:
            return [(self.new.get(place.module) or importlib.import_module(place.module), place.name)
                    for place in self.hand_readers[target]]
        known_as = {one.known_as for one in self.late if one.source == target}
        homes = {self.places[one.user].module for one in self.late if one.source == target and one.user in self.places}
        if target.module in self.old:
            known_as.add(target.name)
            homes |= {new.module for old, new in self.places.items() if old.module == target.module}
        if target in self.places:
            known_as.add(self.places[target].name)
        value = vars(importlib.import_module(target.module)).get(target.name)
        held = {name: _held(module, known_as, value) for name, module in self.new.items()}
        near = [name for name, keys in held.items() if keys and (name in homes or not self._explained(name, target.module, keys))]
        return [(self.new[name], key) for name in near or [name for name in held if held[name]] for key in held[name]]

    def _explained(self, new_module: str, old_module: str, keys: set[str]) -> bool:
        """그 새 파일이 다른 옛 모듈에서도 왔고, 그 옛 모듈이 같은 이름을 알고 있었는지."""
        return any(keys & self.names[origin] for origin in self.origins[new_module] - {old_module})

    def relay(self, target: Place, before: Any, value: Any) -> None:
        """옛 이름에 들어온 값을 새 자리에도 넣는다. 처음 값이 돌아오면 새 자리도 저마다의 처음 값으로 되돌린다."""
        kept = self.swapped.get(target)
        if kept is None:
            found = self.readers(target)
            if not found:
                if self._was_read(target):
                    raise NewPlaceMissingError(f"{target} 을(를) 읽는 새 코드를 찾지 못했습니다. 가짜가 먹지 않은 채 통과할 수 있어 멈춥니다. "
                                               "tests/support/<스위치>_paths.py 의 _PATCHES 에 새 자리를 적어 주세요.")
                return
            kept = self.swapped[target] = Swapped(before, [(module, key, vars(module)[key]) for module, key in found])
        if value is kept.before:
            del self.swapped[target]
        for module, key, first in kept.readers:
            setattr(module, key, first if value is kept.before else value)

    def _was_read(self, target: Place) -> bool:
        """옛 코드는 읽던 이름인지. 새 코드도 부를 때마다 원래 모듈에서 불러오면 넘길 것이 없으니 아니라고 답한다."""
        if target in self.still_late:
            return False
        return target.name in self.names.get(target.module, ()) or any(one.source == target for one in self.late)

    def source_of(self, module: ModuleType, read: Callable[[Any], str]) -> str:
        """옛 모듈에서 나온 새 파일들의 글."""
        names = sorted({new.module for old, new in self.places.items() if old.module == module.__name__})
        return "\n".join(read(self.new[name]) for name in names)


def _made_here(module: ModuleType, name: str) -> bool:
    """남에게서 가져온 이름이 아니라 이 파일이 만든 이름인지. 상수는 만든 곳을 몰라 글에서 찾는다."""
    if name not in vars(module):
        return False
    made_by = getattr(vars(module)[name], "__module__", None)
    if made_by:
        return made_by == module.__name__
    tree = ast.parse(Path(str(module.__file__)).read_text(encoding="utf-8"))
    return any(isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store) and node.id == name
               for line in tree.body if isinstance(line, (ast.Assign, ast.AnnAssign)) for node in ast.walk(line))


def _held(module: ModuleType, names: set[str], value: Any) -> set[str]:
    """이 모듈에서 그 이름이거나 그 물건을 가리키는 이름."""
    same = set() if isinstance(value, PLAIN) else {key for key, one in vars(module).items() if one is value}
    return {name for name in names if name in vars(module)} | same


def _relay_class(names: OldNames) -> type[ModuleType]:
    """값을 넣으면 새 모듈에도 넘기는 모듈."""

    class Relayed(ModuleType):
        """시험이 값을 바꿔 넣는 옛 모듈."""

        def __setattr__(self, name: str, value: Any) -> None:
            before = vars(self).get(name, MISSING)
            names.relay(Place(self.__name__, name), before, value)
            super().__setattr__(name, value)

        def __delattr__(self, name: str) -> None:
            place = Place(self.__name__, name)
            if place in names.swapped and names.swapped[place].before is MISSING:
                names.relay(place, vars(self)[name], MISSING)
            elif names.readers(place):
                raise NewPlaceMissingError(f"{self.__name__}:{name} 을(를) 지우는 시험은 새 코드로 넘기지 못합니다.")
            super().__delattr__(name)

    return Relayed


@dataclass
class Ran:
    """시험 하나가 부른 네이버 함수."""

    new: set[str] = field(default_factory=set)
    old: set[str] = field(default_factory=set)


class Watch:
    """시험마다 새 네이버 함수와 옛 네이버 함수 가운데 무엇이 돌았는지 적는 pytest 플러그인."""

    TOOL = 4
    #: 이 준비물을 쓰는 시험은 같은 주소를 옛 코드와 새 코드에 차례로 묻는다(`tests/domains/test_area_guard.py`). 옛 함수가 도는 것이 맞다.
    ASKS_BOTH = "answers"

    def __init__(self, names: OldNames) -> None:
        self.tests: dict[str, Ran] = {}
        self._now = Ran()
        self._old = {str(module.__file__): name.rpartition(".")[2] for name, module in names.old.items()}
        self._new = tuple(f"{ROOT / 'foms/areas' / area}{os.sep}" for area in AREAS)
        # 스위치를 켜지 않은 구역의 주소는 옛 함수가 받는다. 켠 구역의 옛 함수만 잘못으로 본다.
        on = areas_on()
        self._moved = {(old.module.rpartition(".")[2], old.name) for old, new in names.places.items() if new.module.split(".")[2] in on}
        sys.monitoring.use_tool_id(self.TOOL, "naver_old_names")
        sys.monitoring.register_callback(self.TOOL, sys.monitoring.events.PY_START, self._started)
        sys.monitoring.set_events(self.TOOL, sys.monitoring.events.PY_START)

    def _started(self, code: CodeType, _offset: int) -> Any:
        if code.co_filename.startswith(self._new):
            self._now.new.add(f"{code.co_filename.partition('foms/areas/')[2]}:{code.co_qualname}")
        elif module := self._old.get(code.co_filename):
            if (module, code.co_qualname.partition(".")[0]) not in self._moved:
                return sys.monitoring.DISABLE
            self._now.old.add(f"{module}:{code.co_qualname}")
        else:
            return sys.monitoring.DISABLE
        return None

    @pytest.hookimpl(wrapper=True, tryfirst=True)
    def pytest_runtest_protocol(self, item: pytest.Item) -> Iterator[None]:
        self._now = self.tests[item.nodeid] = Ran()
        return (yield)

    @pytest.hookimpl(wrapper=True)
    def pytest_runtest_call(self, item: pytest.Item) -> Iterator[None]:
        result = yield
        if self._now.old and self.ASKS_BOTH not in getattr(item, "fixturenames", ()):
            pytest.fail(f"새 코드로 돌리는 시험인데 옛 네이버 함수가 돌았습니다: {', '.join(sorted(self._now.old))}", pytrace=False)
        return result

    def pytest_sessionfinish(self, session: pytest.Session) -> None:
        if hasattr(session.config, "workeroutput"):
            session.config.workeroutput["naver_ran"] = {test: [sorted(ran.new), sorted(ran.old)] for test, ran in self.tests.items()}

    @pytest.hookimpl(optionalhook=True)
    def pytest_testnodedown(self, node: Any) -> None:
        for test, (new, old) in getattr(node, "workeroutput", {}).get("naver_ran", {}).items():
            self.tests[test] = Ran(set(new), set(old))

    def pytest_terminal_summary(self, terminalreporter: Any) -> None:
        ran = self.tests.values()
        functions = set().union(*(one.new for one in ran))
        terminalreporter.write_line(
            f"새 네이버 코드로 돌림: 시험 {len(self.tests)}개 가운데 {sum(bool(one.new) for one in ran)}개가 새 함수 {len(functions)}개를 불렀고, "
            f"옛 함수가 돈 시험은 {sum(bool(one.old) for one in ran)}개다.")
        if path := os.environ.get(REPORT_ENV):
            Path(path).write_text(json.dumps({test: {"new": sorted(one.new), "old": sorted(one.old)} for test, one in self.tests.items()},
                                             ensure_ascii=False, indent=1), encoding="utf-8")


def start(config: pytest.Config) -> None:
    """스위치가 켜졌으면 옛 이름에 새 코드를 달고, 무엇이 돌았는지 세기 시작한다."""
    if not areas_on() or config.pluginmanager.has_plugin("naver_old_names"):
        return
    names = OldNames()
    names.attach()
    read = inspect.getsource
    inspect.getsource = lambda thing: names.source_of(thing, read) if any(thing is one for one in names.old.values()) else read(thing)
    config.pluginmanager.register(Watch(names), "naver_old_names")
