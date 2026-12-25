# smoke-select: repo-guard
"""회사 지식 구역의 시험이 정말 새 코드로 도는지, 목록에서 빠진 시험이 없는지 본다.

옛 이름을 새 모듈로 바꿔 주는 자리(``tests/support/knowledge_paths.py``)가 안 켜지면 새 코드로 돌린 시험이 옛 코드로 돌고도
초록이 된다. 여기서 그것을 막는다.
"""
from __future__ import annotations

import ast
import functools
import re
from collections.abc import Iterator
from pathlib import Path

import pytest

from foms.services.brain import ai_gates, embeddings, scope
from tests.support import knowledge_paths as paths

LIST = paths.ROOT / "tools/qa/test_lists/knowledge.txt"
NEW_CODE = paths.ROOT / "foms/areas/knowledge"
OLD_SCOPE = "foms.services.brain.scope"
needs_new = pytest.mark.skipif(not paths.turned_on(), reason="새 코드로 돌릴 때만 본다")


@functools.cache
def _imports(path: Path) -> frozenset[str]:
    """그 파일이 어디서든 import 하는 모듈과 이름. ``from a import b`` 는 ``a`` 와 ``a.b`` 둘 다 넣는다."""
    found: set[str] = set()
    text = path.read_text(encoding="utf-8")
    if not re.search(r"brain|erp_ontology|(from|import) tests", text):
        return frozenset()  # 옛 모듈도 다른 시험 파일도 부르지 않는다. 시간을 아끼려고 풀어 보지 않는다
    for node in ast.walk(ast.parse(text, filename=str(path))):
        if isinstance(node, ast.Import):
            found |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            found |= {node.module, *(f"{node.module}.{alias.name}" for alias in node.names)}
    return frozenset(found)


def _calls_old(path: Path) -> set[str]:
    return set(paths.new_homes()) & _imports(path)


def _tests_that_call_old() -> Iterator[str]:
    """옛 모듈을 바로 부르거나, 다른 시험 · 지원 파일을 거쳐 부르는 시험 파일."""
    files = {path.relative_to(paths.ROOT).with_suffix("").as_posix().replace("/", "."): path
             for path in (paths.ROOT / "tests").rglob("*.py")}
    reached = {name for name, path in files.items() if _calls_old(path)}
    while more := {name for name, path in files.items() if name not in reached and _imports(path) & reached}:
        reached |= more
    skip = {__name__, paths.__name__}
    return (files[name].relative_to(paths.ROOT).as_posix() for name in sorted(reached - skip) if files[name].name.startswith("test_"))


def test_old_names_give_the_code_we_asked_for() -> None:
    home = NEW_CODE if paths.turned_on() else paths.ROOT / "foms/services/brain"
    for module in (scope, ai_gates, embeddings):
        assert home in Path(module.__file__).parents, "PYTEST_PLUGINS=tests.support.knowledge_paths 로 켜지 않았습니다"
    assert Path(scope.can_see.__code__.co_filename).is_relative_to(home)


def test_every_test_that_calls_the_old_modules_is_listed() -> None:
    listed = {line.strip() for line in LIST.read_text(encoding="utf-8").splitlines()}
    assert not [name for name in _tests_that_call_old() if name not in listed], "tools/qa/test_lists/knowledge.txt 에 줄을 더해 주세요"


@needs_new
def test_new_code_does_not_call_the_modules_it_replaced() -> None:
    """새 코드가 옛 모듈을 부르면 오류 클래스와 기억이 두 벌이 되어 404 가 500 이 된다."""
    calls = {path.relative_to(NEW_CODE).as_posix(): sorted(_calls_old(path)) for path in NEW_CODE.rglob("*.py")}
    assert {name: old for name, old in calls.items() if old} == {}


@needs_new
def test_a_fake_goes_into_both_modules_and_each_gets_its_own_back(monkeypatch: pytest.MonkeyPatch) -> None:
    new, old = paths._real_import(paths.new_homes()[OLD_SCOPE][0], fromlist=["x"]), paths._real_import(OLD_SCOPE, fromlist=["x"])
    before = (new.can_see, old.can_see)
    assert before[0] is not before[1]
    with monkeypatch.context() as patch:
        patch.setattr(scope, "can_see", len)
        assert (new.can_see, old.can_see) == (len, len)
    assert (new.can_see, old.can_see) == before
    with monkeypatch.context() as patch:
        patch.setattr(f"{OLD_SCOPE}.can_see", len)
        assert (new.can_see, old.can_see) == (len, len)
    assert (new.can_see, old.can_see) == before


@needs_new
def test_a_fake_for_a_name_the_new_code_does_not_read_is_refused() -> None:
    with pytest.raises(AttributeError):
        scope.no_such_name = len
