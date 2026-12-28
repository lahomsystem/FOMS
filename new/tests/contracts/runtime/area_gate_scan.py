"""옛 코드가 새 구역을 스위치 문 없이 부르는 곳을 찾는다. 층 규칙 시험이 부른다.

스위치를 거치지 않고 부르면 꺼 둔 구역의 새 코드가 모든 직원에게 돈다. 문 안에서만 부르는 모양은 그대로 통과한다.
구역이 늘거나 옛 함수에 문을 더 달아도 적어 줄 목록이 없다::

    if uses_new("commission"):
        return new_rules.save(...)
"""

from __future__ import annotations

import ast
from collections.abc import Iterator

AREAS = "foms.areas"
NEW_CODE = ("foms/areas/", "foms/core/")  # 이쪽끼리의 규칙은 tools/qa/clean_area.py 가 본다
INSTALLER = "foms/platform/new_areas.py"  # 구역 폴더를 훑어 앱에 다는 자리
GATES = frozenset({"uses_new", "uses_new_offline"})


def ungated_calls(rel: str, tree: ast.Module) -> Iterator[str]:
    """``"<파일>::<부른 구역 모듈>"``. 문 밖에서 부르는 것만."""
    if rel.startswith(NEW_CODE) or rel == INSTALLER:
        return
    here = rel.split("/")[:-1]
    borrowed = dict(pair for node in ast.walk(tree) for pair in _borrowed(node, here))
    parents = {child: node for node in ast.walk(tree) for child in ast.iter_child_nodes(node)}
    used: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and node.id in borrowed:
            used.add(node.id)
            if borrowed[node.id].split(".")[2] not in _gates_around(node, parents):
                yield f"{rel}::{borrowed[node.id]}"
        elif isinstance(node, ast.Constant) and str(node.value).startswith(f"{AREAS}."):
            yield f"{rel}::{node.value}"  # 이름을 글자로 적어 부르는 모양(import_module)
    # 가져오기만 해도 다른 파일이 이 파일을 거쳐 문 없이 부를 수 있다.
    yield from (f"{rel}::{module}" for name, module in borrowed.items() if name not in used)


def _borrowed(node: ast.AST, here: list[str]) -> Iterator[tuple[str, str]]:
    """이 import 가 새 구역에서 들여온 (이 파일에서 쓰는 이름, 구역 모듈)."""
    if isinstance(node, ast.Import):
        pairs = [(alias.asname or alias.name, alias.name) for alias in node.names]
    elif isinstance(node, ast.ImportFrom):
        up = here[:len(here) - node.level + 1] if node.level else []
        base = ".".join([*up, *([node.module] if node.module else [])])
        pairs = [(alias.asname or alias.name, f"{base}.{alias.name}") for alias in node.names]
    else:
        return
    # 구역 이름까지 적지 않고 통째로 들여오면(foms.areas) 어느 문을 지나야 하는지 알 수 없어 막힌다.
    yield from ((name, f"{module}.*" if module == AREAS else module) for name, module in pairs if f"{module}.".startswith(f"{AREAS}."))


def _gates_around(node: ast.AST, parents: dict[ast.AST, ast.AST]) -> set[str]:
    """이 자리를 감싼 문의 스위치 이름. ``else`` 쪽은 꺼졌을 때 도는 곳이라 세지 않는다."""
    names: set[str] = set()
    while (above := parents.get(node)) is not None:
        if isinstance(above, (ast.If, ast.IfExp)) and isinstance(above.test, ast.Call):
            body = above.body if isinstance(above.body, list) else [above.body]
            gate, first = above.test.func, (above.test.args or [None])[0]
            if node in body and getattr(gate, "id", getattr(gate, "attr", "")) in GATES and isinstance(first, ast.Constant):
                names.add(str(first.value))
        node = above
    return names
