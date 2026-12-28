"""코드의 지문. 뜻이 바뀌지 않는 고침(줄 끝 · 주석 · 빈 줄 · 설명글)에는 바뀌지 않는다."""
from __future__ import annotations

import ast
import copy
import hashlib
from collections.abc import Iterable

from tools.qa.code_names import FUNCTIONS, uses_of
from tools.qa.code_shape import decorator_name, shape_of, without_doc
from tools.qa.code_tree import Module, Tree
from tools.qa.move_table import Place

LENGTH = 16
#: 표에서 파일의 이름 모두를 가리키는 글.
WHOLE = "*"


def text_id(raw: bytes) -> str:
    """글 지문. 깃이 이 글에 붙이는 번호의 앞부분이라, 커밋한 적이 있는 글이면 깃에서 되찾을 수 있다."""
    plain = raw.replace(b"\r\n", b"\n")
    return hashlib.sha1(b"blob %d\0" % len(plain) + plain, usedforsecurity=False).hexdigest()[:LENGTH]


def text_print(text: str) -> str:
    """파이썬이 아닌 글의 뜻 지문. 줄 끝 공백만 고른다."""
    return hashlib.sha256("\n".join(line.rstrip() for line in text.splitlines()).encode("utf-8")).hexdigest()[:LENGTH]


def name_print(tree: Tree, place: Place) -> str:
    """파이썬 이름 하나의 뜻 지문. 없는 이름이면 빈 글."""
    module = tree.file(place.path)
    if not module or place.name not in module.units:
        return ""
    shape = shape_of(tree, module, module.units[place.name], loose=True)
    return text_print("\n".join([shape.text, *(ref.asked for ref in shape.refs)]))


def dropped_decorators(tree: Tree, place: Place, names: Iterable[str]) -> str:
    """이 함수에 붙은 데코레이터 가운데 옮길 때 떼는 것의 글."""
    module = tree.file(place.path)
    unit = module.units.get(place.name) if module else None
    found = [d for node in (unit.nodes if unit else []) for d in getattr(node, "decorator_list", [])]
    return " ".join(f"@{ast.unparse(d)}" for d in found if decorator_name(d) in names)


def left_names(tree: Tree, path: str, moved: Iterable[str]) -> list[str]:
    """파이썬 파일에서 표로 옮기지 않은 이름. 다른 파일이면 빈 목록."""
    module = tree.file(path) if path.endswith(".py") else None
    return [name for name in module.units if name not in moved and WHOLE not in moved] if module else []


def file_print(tree: Tree, path: str, moved: frozenset[str] = frozenset()) -> str:
    """파일의 뜻 지문. ``moved`` 는 표로 옮긴 이름이라 빼고 잰다. 남는 것이 없으면 빈 글.

    ``moved`` 에 ``*`` 가 있으면 이름 모두를 뺀다.
    """
    module = tree.file(path) if path.endswith(".py") else None
    if not module:
        return text_print(tree.raw(path))
    names = module.units.keys() if WHOLE in moved else moved & module.units.keys()
    gone = {id(node) for name in names for node in module.units[name].nodes}
    left = [node for unit in module.units.values() for node in unit.nodes if id(node) not in gone] + module.loose
    if moved and not left:
        return ""
    left = sorted({id(node): node for node in left}.values(), key=lambda node: node.lineno)
    return text_print("\n".join([*_imports(module, left if moved else None), *map(_dump, left)]))


def _imports(module: Module, users: list[ast.stmt] | None) -> list[str]:
    """import 한 이름. ``users`` 를 주면 그 줄들이 쓰는 것만 준다."""
    used = module.imports.keys() if users is None else uses_of(users, module.package).names()
    return [*(f"{name}={source.module}.{source.name}" for name, source in sorted(module.imports.items()) if name in used), *module.stars]


def _dump(node: ast.stmt) -> str:
    """설명글을 뺀 구문 나무의 글."""
    plain = copy.deepcopy(node)
    for part in ast.walk(plain):
        if isinstance(part, (*FUNCTIONS, ast.ClassDef)):
            part.body = without_doc(part.body)
    return ast.dump(plain)
