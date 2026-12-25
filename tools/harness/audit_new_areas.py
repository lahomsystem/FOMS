"""새 구역의 함수가 어느 쓰기 주소를 맡는지 잇는다.

새 구역의 함수에는 주소도 쓰기 방법도 적혀 있지 않다. 구역의 ``NEW_VIEWS``(옛 endpoint → 새 함수)를 읽어
옛 라우트에서 가져온다. 앱을 띄우지 않고 글자만 읽는다. 앱을 띄우면 훑는 시간보다 여는 시간이 더 길다.

읽을 줄 모르는 모양을 만나면 :class:`ValueError` 를 낸다. 넘어가면 그 주소는 아무도 보지 않게 된다.
"""

from __future__ import annotations

import ast
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from tools.qa.clean_area import CORE, names_of

#: 쓰기로 보는 HTTP 메서드.
WRITE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})

Function = ast.FunctionDef | ast.AsyncFunctionDef


class Index(Protocol):
    """파일을 한 번만 읽게 해 주는 색인(``audit_coverage_scan._ModuleIndex``)."""

    def load(self, path: Path) -> tuple[dict[str, ast.FunctionDef], dict[str, Path]]: ...
    def tree(self, path: Path) -> ast.Module: ...
    def modules(self, path: Path) -> dict[str, Path]: ...
    def find(self, path: Path, name: str) -> tuple[Path, ast.FunctionDef] | None: ...


@dataclass(frozen=True)
class Found:
    """찾아낸 함수와 그 파일."""

    path: Path
    node: Function


@dataclass(frozen=True)
class NewAddress:
    """새 함수가 맡은 쓰기 주소 하나. 옛 주소를 이어받지 않은 새 주소면 ``old`` 가 없다."""

    view: Found
    methods: frozenset[str]
    old: Found | None


def route_methods(call: ast.expr) -> set[str]:
    """``@bp.route(...)`` 나 ``bp.add_url_rule(...)`` 에 적힌 메서드. 라우트가 아니거나 적지 않았으면 비어 있다."""
    if not isinstance(call, ast.Call):
        return set()
    func = call.func
    name = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", "")
    if name in ("post", "put", "patch", "delete"):
        return {name.upper()}
    if name not in ("route", "add_url_rule"):
        return set()
    values = _keyword(call, "methods")
    if not isinstance(values, (ast.List, ast.Tuple, ast.Set)):
        return set()
    return {str(e.value).upper() for e in values.elts if isinstance(e, ast.Constant) and isinstance(e.value, str)}


def new_addresses(root: Path, index: Index) -> Iterator[NewAddress]:
    """``root`` 아래 모든 새 구역이 맡은 쓰기 주소."""
    old_routes: dict[str, tuple[Found, set[str]]] = {}
    for area in names_of(root):
        routes = root / "foms/areas" / area / "routes"
        if area == CORE or not (table := _routes_file(routes)):
            continue
        old_routes = old_routes or _old_routes(root, index)
        for endpoint, view in _new_views(table, index).items():
            if endpoint not in old_routes:
                raise ValueError(f"{area}: 옛 주소 {endpoint} 를 찾지 못했다")
            old, methods = old_routes[endpoint]
            if writes := methods & WRITE_METHODS:
                yield NewAddress(view, frozenset(writes), old)
        for path in sorted(routes.rglob("*.py")) or [table]:
            yield from _added_rules(path, index)


def _routes_file(routes: Path) -> Path | None:
    return next((f for f in (routes / "__init__.py", routes.with_suffix(".py")) if f.exists()), None)


def _keyword(call: ast.Call, name: str) -> ast.expr | None:
    return next((k.value for k in call.keywords if k.arg == name), None)


def _new_views(path: Path, index: Index) -> dict[str, Found]:
    """파일의 ``NEW_VIEWS`` 를 푼다. 하위 모듈의 표를 모은 것(``**api.NEW_VIEWS``)이면 따라 들어간다."""
    table = _assigned(index.tree(path), "NEW_VIEWS")
    if table is None:
        return {}
    if not isinstance(table, ast.Dict):
        raise ValueError(f"{path}:{table.lineno}: NEW_VIEWS 는 표로 적어야 읽을 수 있다")
    views: dict[str, Found] = {}
    for key, value in zip(table.keys, table.values):
        if isinstance(key, ast.Constant):
            views[str(key.value)] = _function(value, path, index)
        elif key is None and isinstance(value, ast.Attribute) and isinstance(value.value, ast.Name) and value.attr == "NEW_VIEWS" and value.value.id in index.modules(path):
            views |= _new_views(index.modules(path)[value.value.id], index)
        else:
            raise ValueError(f"{path}:{value.lineno}: NEW_VIEWS 의 이 줄은 읽을 수 없다")
    return views


def _assigned(tree: ast.Module, name: str) -> ast.expr | None:
    """모듈 맨 위에서 ``name`` 에 넣은 값."""
    for node in tree.body:
        targets = node.targets if isinstance(node, ast.Assign) else [node.target] if isinstance(node, ast.AnnAssign) else []
        if any(isinstance(target, ast.Name) and target.id == name for target in targets):
            return node.value  # type: ignore[union-attr]  # 위에서 두 가지 대입문만 남겼다
    return None


def _function(value: ast.expr, path: Path, index: Index) -> Found:
    """``함수`` 또는 ``모듈.함수`` 가 가리키는 정의. 다른 파일에서 가져온 것이면 따라간다."""
    if isinstance(value, ast.Attribute) and isinstance(value.value, ast.Name):
        module, name = index.modules(path).get(value.value.id), value.attr
    else:
        module, name = path, getattr(value, "id", "")
    if module is not None and (found := index.find(module, name)):
        return Found(*found)
    raise ValueError(f"{path}:{value.lineno}: 새 함수 {ast.unparse(value)} 의 정의를 찾지 못했다")


def _added_rules(path: Path, index: Index) -> Iterator[NewAddress]:
    """``bp.add_url_rule(..., view_func=함수, methods=[...])`` 로 새로 연 쓰기 주소. 데코레이터로 연 것은 스캐너가 본다."""
    for node in ast.walk(index.tree(path)):
        if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "add_url_rule"):
            continue
        writes = route_methods(node) & WRITE_METHODS
        view = _keyword(node, "view_func")
        if writes and view is not None:
            yield NewAddress(_function(view, path, index), frozenset(writes), None)


def _old_routes(root: Path, index: Index) -> dict[str, tuple[Found, set[str]]]:
    """endpoint → (옛 함수, 메서드). 주소를 둘 단 함수는 메서드를 합친다."""
    routes: dict[str, tuple[Found, set[str]]] = {}
    new = root / "foms/areas"
    for path in sorted((root / "foms").rglob("*.py")):
        if path.is_relative_to(new):
            continue
        for node in ast.walk(index.tree(path)):
            if not isinstance(node, Function):
                continue
            for call in node.decorator_list:
                if isinstance(call, ast.Call) and (blueprint := _blueprint(call, path, index)):
                    named = _keyword(call, "endpoint")
                    endpoint = f"{blueprint}.{named.value if isinstance(named, ast.Constant) else node.name}"
                    routes.setdefault(endpoint, (Found(path, node), set()))[1].update(route_methods(call))
    return routes


def _blueprint(route: ast.Call, path: Path, index: Index) -> str | None:
    """``@bp.route(...)`` 의 ``bp`` 에 붙은 이름. 라우트가 아니면 없다."""
    func = route.func
    if not (isinstance(func, ast.Attribute) and func.attr in ("route", "get", "post", "put", "patch", "delete") and isinstance(func.value, ast.Name)):
        return None
    name, module, seen = func.value.id, path, set()
    while module is not None and module not in seen:
        seen.add(module)
        made = _assigned(index.tree(module), name)
        if isinstance(made, ast.Call) and made.args and isinstance(made.args[0], ast.Constant):
            return str(made.args[0].value)
        module = index.load(module)[1].get(name)
    return None
