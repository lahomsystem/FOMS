"""회사 지식 구역의 시험을 옛 코드로도 새 코드로도 돌리는 자리.

시험 파일은 옛 이름(``from foms.services.brain import scope``)을 그대로 쓴다. 환경변수 ``FOMS_NEW_AREAS`` 에
``knowledge`` 가 있으면 **시험 파일이** 옛 이름을 import 할 때만 옮긴 표(``tools/qa/moves/knowledge``)에서 새 자리를
찾아 새 모듈을 준다. 옛 코드가 옛 코드를 부르는 것은 건드리지 않는다. 워커 · 밤 작업 · 상담 쪽 옛 코드는 스위치가
켜져도 옛 모듈을 쓰기 때문이다.

시험 파일을 하나하나 고치지 않는 까닭: 옛 시험은 다른 작업이 계속 고치고 더한다. 여기서 한 번에 바꾸면 새로 더한 시험도
저절로 새 코드로 돌고, 확인하는 줄에는 손이 가지 않는다.

앱보다 먼저 읽혀야 한다. 켜졌는지는 ``tests/domains/test_knowledge_paths.py`` 가 본다.
"""
from __future__ import annotations

import ast
import builtins
import contextlib
import importlib
import json
import os
import sys
from collections.abc import Callable, Iterator, Mapping, Sequence
from functools import cache
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from foms.core.company import company_id
from foms.core.memo import TimedMemo
from tests.support.area_paths import AREAS_ENV, ROOT

AREA = "knowledge"
TABLE = ROOT / "tools/qa/moves/knowledge/R10-m0.json"
#: 옛 화면(접목판 스위치가 꺼진 사람의 화면)만 보는 시험. 새 코드에는 그 화면이 없어 켰을 때는 돌리지 않는다.
OLD_SCREEN = ROOT / "tests/support/knowledge_old_screen.txt"
#: 옛 템플릿 · 스크립트의 파일 이름이 화면에 있는지 보는 시험. 새 화면이 같은 HTML 을 그리는지는 tests/domains/test_knowledge_screens_same.py 가 본다.
OLD_NAMES = ROOT / "tests/support/knowledge_old_names.txt"
_TESTS = str(ROOT / "tests") + os.sep
#: 가짜를 잠시 끼우는 문. 새 코드와 옛 코드가 저마다 제 목록에서 가짜를 찾으므로 둘 다 연다.
FAKE_DOORS = frozenset({"embedder_source", "judge_source", "catalog_source"})
#: 새 코드로 돌릴 때도 옛것을 받는 이름. {시험 파일: 이름들}.
#: 앞의 다섯은 상담 쪽 옛 코드에 끼우는 가짜가 내는 오류다. 옛 코드는 옛 오류만 잡으므로 새 오류를 내면 다른 일이 된다.
#: 마지막은 옛 화면 스크립트의 글과 옛 모듈의 설명글을 견주는 글자 시험이다.
FROM_OLD: Mapping[str, frozenset[str]] = {
    "tests/support/cs_agent_fakes.py": frozenset({"JudgeUnavailable"}),
    "tests/domains/test_cs_differs_new.py": frozenset({"JudgeUnavailable"}),
    "tests/domains/test_cs_handoff_learning_auto.py": frozenset({"JudgeUnavailable"}),
    "tests/domains/test_cs_learn_held.py": frozenset({"JudgeUnavailable"}),
    "tests/domains/test_cs_learn_update_place.py": frozenset({"EmbedUnavailable"}),
    "tests/domains/test_brain_fix_perm_releases.py": frozenset({"__doc__"}),
}
#: 옮긴 뒤 다시 나눈 파일. {옛 모듈: 덧붙일 새 모듈} — 표에는 없지만 옛 모듈이 하던 일의 한 토막을 맡는다.
SPLIT_OFF: Mapping[str, tuple[str, ...]] = {
    "foms.services.brain.apply": ("foms.areas.knowledge.service.propose.link_apply",),
}
_real_import = builtins.__import__


def _dotted(path: str) -> str:
    return path.removesuffix(".py").replace("/", ".")


@cache
def new_homes() -> Mapping[str, tuple[str, ...]]:
    """{옛 모듈: 새 모듈들}. 옛 파일 하나가 이름별로 갈렸으면 새 모듈이 여럿이다."""
    homes: dict[str, dict[str, None]] = {}
    for new, move in json.loads(TABLE.read_text(encoding="utf-8"))["moves"].items():
        for place in move["from"]:
            homes.setdefault(_dotted(place.partition(":")[0]), {})[_dotted(new)] = None
    return {old: (*new, *SPLIT_OFF.get(old, ())) for old, new in homes.items()}


def _source_of(old: str, name: str) -> tuple[str, str] | None:
    """옛 모듈이 남에게서 가져와 내주던 이름이면 (가져온 모듈, 그 안의 이름). 스스로 정한 이름이면 None."""
    path = ROOT / (old.replace(".", "/") + ".py")
    for node in ast.parse(path.read_text(encoding="utf-8")).body:
        if isinstance(node, ast.ImportFrom) and node.module and not node.level:
            for alias in node.names:
                if (alias.asname or alias.name) == name:
                    return node.module, alias.name
    return None


class MovedModule(ModuleType):
    """옮긴 옛 모듈 하나를 대신한다. 새 자리는 하나일 수도, 이름별로 갈려 여럿일 수도 있다.

    읽기: 새 자리의 것을 준다. 옛 모듈이 남에게서 가져와 내주기만 하던 이름은 그 남의 새 자리에서, 옮기지 않은 이름
    (메뉴 문 · 블루프린트)은 옛 모듈에서 준다.

    바꿔치기: 그 이름을 가진 새 모듈 모두와 옛 모듈에 함께 넣는다. 상담 · 스크립트 같은 옛 코드는 스위치가 켜져도 옛
    모듈을 쓰므로, 한 시험이 두 쪽을 다 지날 때 가짜가 한쪽에만 끼워지면 안 된다. 새 자리에 없는 이름이면 AttributeError 로
    알린다. 가짜가 안 끼워진 채 초록이 되면 안 되기 때문이다.
    """

    def __init__(self, old: str, from_old: frozenset[str]) -> None:
        homes = [importlib.import_module(name) for name in new_homes()[old]]
        super().__init__(old, homes[0].__doc__)
        self.__dict__.update({name: getattr(self._old(), name) for name in from_old if hasattr(self._old(), name)})
        self.__dict__.update(_homes=homes, _originals={}, __file__=homes[0].__file__)

    def _old(self) -> ModuleType:
        return importlib.import_module(self.__name__)

    def _new_holders(self, name: str) -> list[ModuleType]:
        return [home for home in self.__dict__["_homes"] if hasattr(home, name)]

    def _holders(self, name: str) -> list[ModuleType]:
        found, old = self._new_holders(name), self._old()
        if not found and (not hasattr(old, name) or _source_of(self.__name__, name)):
            raise AttributeError(f"{self.__name__}.{name} 은(는) 새 코드에서 읽지 않는 이름입니다")
        return [*found, old] if hasattr(old, name) else found

    def __getattr__(self, name: str) -> Any:
        found = self._new_holders(name)
        if found:
            value = getattr(found[0], name)
            if isinstance(value, TimedMemo) and not isinstance(getattr(self._old(), name), TimedMemo):
                return remembered(value)
            return _in_both(value, getattr(self._old(), name)) if name in FAKE_DOORS else value
        source = _source_of(self.__name__, name)
        if source and source[0] in new_homes():
            return getattr(module_for(source[0]), source[1])
        return getattr(self._old(), name)

    def __setattr__(self, name: str, value: Any) -> None:
        holders, originals = self._holders(name), self.__dict__["_originals"]
        kept = originals.setdefault(name, [getattr(holder, name) for holder in holders])
        restoring = value is kept[0]  # monkeypatch 는 읽어 둔 값을 도로 넣는다. 모듈마다 제 것을 돌려준다
        for holder, original in zip(holders, kept, strict=True):
            setattr(holder, name, original if restoring else value)
        if restoring:
            del originals[name]


def remembered(memo: TimedMemo[Any]) -> dict[Any, Any]:
    """바탕의 기억이 이 회사 몫으로 지금 들고 있는 것(사전을 들여다보던 옛 시험에 보여 준다)."""
    return {key: value for (company, key), (_since, value) in memo._kept.items() if company == company_id.get()}


def _in_both(new: Callable[..., Any], old: Callable[..., Any]) -> Callable[..., Any]:
    """가짜를 끼우는 문(``embedder_source`` 따위)을 새 모듈과 옛 모듈에서 함께 연다."""
    @contextlib.contextmanager
    def both(fake: Any) -> Iterator[None]:
        with new(fake), old(fake):
            yield
    return both


class PackageView(ModuleType):
    """옛 모듈로 가는 길에 있는 묶음(``foms`` · ``foms.services`` · ``foms.services.brain``)을 대신한다.

    옮긴 모듈로 가는 이름만 새 모듈로 주고 나머지는 진짜 묶음의 것을 준다.
    """

    def __init__(self, name: str, from_old: frozenset[str]) -> None:
        super().__init__(name)
        self.__dict__["_from_old"] = from_old

    def __getattr__(self, name: str) -> Any:
        full = f"{self.__name__}.{name}"
        if _leads_to_moved(full):
            return module_for(full, self.__dict__["_from_old"])
        real = importlib.import_module(self.__name__)
        return getattr(real, name) if hasattr(real, name) else importlib.import_module(full)

    def __setattr__(self, name: str, value: Any) -> None:
        if name.startswith("__"):
            super().__setattr__(name, value)
            return
        if _leads_to_moved(f"{self.__name__}.{name}"):
            raise AttributeError(f"{self.__name__}.{name} 은(는) 통째로 바꿔치기하지 않습니다")
        setattr(importlib.import_module(self.__name__), name, value)


def _leads_to_moved(name: str) -> bool:
    return any(old == name or old.startswith(f"{name}.") for old in new_homes())


@cache
def module_for(old: str, from_old: frozenset[str] = frozenset()) -> ModuleType:
    """옛 모듈 이름에 새 코드의 모듈을 준다. 옮긴 모듈로 가는 길에 있는 묶음 이름이면 :class:`PackageView` 다."""
    return MovedModule(old, from_old) if old in new_homes() else PackageView(old, from_old)


def _wanted(name: str, fromlist: Sequence[str] | None) -> str | None:
    """이 import 문이 옮긴 모듈을 부르면 돌려줄 모듈의 옛 이름. 아니면 None."""
    if name in new_homes():
        return name if fromlist else name.partition(".")[0]
    if fromlist and any(_leads_to_moved(f"{name}.{part}") for part in fromlist):
        return name
    return None


def _test_file(caller: Mapping[str, Any]) -> str:
    """부르는 쪽이 시험 파일이면 뿌리에서 본 경로, 아니면 빈 글."""
    path = str(caller.get("__file__") or "")
    return Path(path).relative_to(ROOT).as_posix() if path.startswith(_TESTS) else ""


def _import(name: str, globals: Mapping[str, Any] | None = None, locals: Mapping[str, Any] | None = None,  # noqa: A002 — 파이썬이 이 이름으로 부른다
            fromlist: Sequence[str] | None = (), level: int = 0) -> ModuleType:
    if level == 0 and name.partition(".")[0] == "foms":
        caller = globals or sys._getframe(1).f_globals
        if name == "foms" and caller.get("__name__") == "_pytest.monkeypatch":
            return module_for("foms")  # setattr("foms.services.brain….이름", 가짜): 글자로 적은 자리도 새 모듈로 간다
        wanted = _wanted(name, fromlist) if _test_file(caller) else None
        if wanted:
            return module_for(wanted, FROM_OLD.get(_test_file(caller), frozenset()))
    return _real_import(name, globals, locals, fromlist, level)


def turned_on() -> bool:
    """새 코드로 시험하라고 했는가."""
    return AREA in os.environ.get(AREAS_ENV, "").split(",")


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    """켜졌을 때 옛 화면만 보는 시험과 옛 파일 이름을 보는 시험을 건너뛴다."""
    if not turned_on():
        return
    reasons = {OLD_SCREEN: "옛 화면은 새 코드로 옮기지 않는다", OLD_NAMES: "옛 파일 이름을 본다. 새 화면은 test_knowledge_screens_same.py 가 옛 화면과 견준다"}
    skipped = {name: reason for path, reason in reasons.items() for name in path.read_text(encoding="utf-8").split()}
    for item in items:
        if reason := skipped.get(item.nodeid.partition("[")[0]):
            item.add_marker(pytest.mark.skip(reason=reason))


if turned_on():
    builtins.__import__ = _import
