"""기능 목록의 서버 줄(주소 · DB 칸 · 빌려 쓰는 곳)이 새 코드의 어디에 있는지 찾는다. `feature_match.py` 가 불러 쓴다."""
from __future__ import annotations

import ast
import importlib
import inspect
import os
from collections import defaultdict
from collections.abc import Iterator
from functools import cached_property
from pathlib import Path

from tools.qa.areas import is_product, tracked
from tools.qa.feature_list import ROOT, Code, Module

KEPT = "옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다)"
FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef)


def _statements(node: ast.AST) -> Iterator[tuple[ast.AST, int]]:
    """안의 모든 조각과, 그 조각이 든 문장의 첫 줄."""
    todo = [(node, getattr(node, "lineno", 0))]
    while todo:
        one, line = todo.pop()
        line = one.lineno if isinstance(one, ast.stmt) else line
        yield one, line
        todo += [(child, line) for child in ast.iter_child_nodes(one)]


class Server:
    """새 구역 폴더들의 서버 코드."""

    def __init__(self, folders: list[str]) -> None:
        os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")
        os.environ.setdefault("SECRET_KEY", "feature-match")
        self.folders = folders

    @cached_property
    def views(self) -> dict[str, str]:
        """{`GET /주소`: `파일 (함수)`}"""
        app = importlib.import_module("app").app
        addresses = importlib.import_module("foms.platform.new_areas").addresses
        new, added = {}, set()
        for folder in self.folders:
            blueprints, new_views = addresses(folder)
            new |= new_views
            added |= {blueprint.name for blueprint in blueprints}
        new |= {endpoint: view for endpoint, view in app.view_functions.items() if endpoint.rpartition(".")[0] in added}
        found = {}
        for rule in app.url_map.iter_rules():
            if rule.endpoint in new:
                view = inspect.unwrap(new[rule.endpoint])
                path = Path(inspect.getsourcefile(view) or "").relative_to(ROOT).as_posix()
                found[f"{'/'.join(sorted(rule.methods - {'HEAD', 'OPTIONS'}))} {rule.rule}"] = f"{path} ({view.__name__})"
        return found

    @cached_property
    def models(self) -> dict[str, str]:
        """{DB 표 이름: 모델 이름}"""
        importlib.import_module("app")
        base = importlib.import_module("db").Base
        return {str(m.local_table.name): m.class_.__name__ for m in base.registry.mappers}

    @cached_property
    def reached(self) -> list[tuple[Module, ast.AST]]:
        """새 코드와, 새 코드가 이름을 따라 닿는 옛 공용 함수. 새 코드가 앞에 온다."""
        code = Code([path for path in tracked(ROOT) if path.endswith(".py") and is_product(path)])
        own = [m for m in code.modules.values() if self.is_new(m.path)]
        found = {id(m.tree): (m, m.tree) for m in own}
        for module in own:
            for node in module.functions.values():
                found |= {id(one[1]): one for one in code.reach(module, node) if not self.is_new(one[0].path)}
        return list(found.values())

    def is_new(self, path: str) -> bool:
        return path.startswith(tuple(f"foms/areas/{folder}/" for folder in self.folders))

    def column(self, name: str) -> dict[str, set[int]]:
        """{그 칸을 부르는 파일: 부르는 줄}. `모델.칸` 이라고 바로 적은 곳이 있으면 그곳만 고른다."""
        table, _, column = name.partition(".")
        model = self.models.get(table, "")
        sure: dict[str, set[int]] = defaultdict(set)
        likely: dict[str, set[int]] = defaultdict(set)
        for module, node in self.reached:
            parts = list(_statements(node))
            if not any(isinstance(one, ast.Name) and one.id == model for one, _ in parts):
                continue
            for one, line in parts:
                if isinstance(one, ast.Attribute) and one.attr == column:
                    direct = isinstance(one.value, ast.Name) and one.value.id == model
                    (sure if direct else likely)[module.path].update((one.lineno, line))
                elif isinstance(one, ast.Call) and any(k.arg == column for k in one.keywords):
                    direct = isinstance(one.func, ast.Name) and one.func.id == model
                    (sure if direct else likely)[module.path].update((one.lineno, line))
        new_first = [{path: lines for path, lines in found.items() if self.is_new(path) is new}
                     for new in (True, False) for found in (sure, likely)]
        return next((found for found in new_first if found), {})


def borrowed(name: str) -> bool:
    """`쓰는 파일 → 모듈.이름` 이나 `쓰는 파일 → 화면 파일` 이 아직 그대로 이어져 있는가."""
    user, _, used = name.partition(" → ")
    if not (ROOT / user).is_file():
        return False
    text = (ROOT / user).read_text(encoding="utf-8-sig")
    if "/" in used:
        return (ROOT / used).is_file() and Path(used).name in text
    module, _, inner = used.partition(".")
    return module in text and inner in text
