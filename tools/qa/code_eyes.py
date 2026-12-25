"""도구가 같다고 증명하지 못해 사람이 눈으로 봐야 하는 것을 모은다."""
from __future__ import annotations

import ast
import re
from collections.abc import Iterator
from pathlib import Path

from tools.qa.code_shape import decorator_name
from tools.qa.code_tree import OWN_PLACE, Module, Tree, Unit
from tools.qa.move_table import Place, Table

#: 만들고 나면 바뀌지 않는 것을 주는 함수.
_FIXED = {"frozenset", "tuple", "str", "int", "float", "bool", "bytes", "re.compile", "Decimal", "timedelta", "datetime.timedelta",
          "ZoneInfo", "MappingProxyType", "TypeVar", "namedtuple", "NewType"}
_REGISTERS = re.compile(r"\.(?:route|get|post|put|delete|patch|task|job|register|command|listens_for|errorhandler|\w*_request|connect|on)$")
_SKIPPED = {".git", ".venv", "venv", "node_modules", "__pycache__", "docs", "static", "backups", "var"}


def is_changeable(unit: Unit) -> bool:
    """값을 담아 두고 고칠 수 있는 모듈 상수인가. 두 벌이 되면 서로 다른 값을 담을 수 있다."""
    if unit.kind != "상수":
        return False
    values = [getattr(node, "value", None) for node in unit.nodes]
    return len(values) > 1 or not isinstance(unit.nodes[0], (ast.Assign, ast.AnnAssign)) or _changeable(values[0])


def _changeable(value: ast.expr | None) -> bool:
    if isinstance(value, ast.Call):
        return ast.unparse(value.func) not in _FIXED
    if isinstance(value, ast.Tuple):
        return any(_changeable(part) for part in value.elts)
    return isinstance(value, (ast.List, ast.Dict, ast.Set, ast.ListComp, ast.DictComp, ast.SetComp))


def unit_eyes(place: Place, new: Place, unit: Unit, table: Table) -> Iterator[str]:
    """옮긴 이름 하나에서 눈으로 볼 것."""
    if is_changeable(unit):
        yield f"모듈에 담아 둔 값: {place} — 옛 코드와 새 코드가 함께 도는 동안 두 벌이 된다. 돌면서 고치는 값이면 한 벌만 써야 한다"
    if unit.uses.rebound:
        yield f"global 로 고치는 값: {place} — {', '.join(sorted(unit.uses.rebound))}"
    if own := unit.uses.names() & {*OWN_PLACE}:
        yield f"파일 자리에 따라 값이 달라짐: {place} — {', '.join(sorted(own))}"
    decorators = [d for node in unit.nodes for d in getattr(node, "decorator_list", [])]
    for decorator in decorators:
        name = decorator_name(decorator)
        if name in table.drop_decorators:
            yield f"표대로 뗀 데코레이터: {place} — @{ast.unparse(decorator)} (구역 스위치에 이 주소가 달렸는지 볼 것)"
        elif _REGISTERS.search(name):
            yield f"이름으로 등록하는 데코레이터: {place} — @{ast.unparse(decorator)} (옛 코드와 두 번 등록되지 않는지 볼 것)"
    if decorators and place.name != new.name:
        yield f"데코레이터가 붙은 함수의 이름을 바꿈: {place} → {new.name}"


def file_eyes(module: Module, table: Table) -> Iterator[str]:
    """옛 파일 하나에서 눈으로 볼 것."""
    left = [name for name in module.units if Place(module.path, name) not in table.moves]
    if left:
        yield f"표에 적지 않은 옛 이름: {module.path} — {', '.join(left)}"
    for node in module.loose:
        yield f"옛 파일을 읽을 때 도는 줄(옮기지 않음): {module.path}:{node.lineno} — {ast.unparse(node).splitlines()[0][:100]}"
    changers = {name: unit.names[0] for unit in module.units.values() for name in unit.uses.rebound}
    for name, changer in changers.items():
        homes = {table.moves[p].path if p in table.moves else p.path for p in (Place(module.path, name), Place(module.path, changer))}
        if len(homes) > 1:
            yield f"고치는 함수와 값이 다른 파일로 갈라짐: {module.path}:{name} — {changer}() 가 고친 값이 다른 쪽에는 안 보인다"


def written_names(root: Path, paths: list[str]) -> Iterator[str]:
    """옛 파일을 글자로 가리키는 곳. 바꿔치기(patch) · 작업 이름처럼 코드만 옮기면 따라오지 않는 것이다."""
    dotted = [path.removesuffix(".py").removesuffix("/__init__").replace("/", ".") for path in paths]
    pattern = re.compile("[\"'](?:" + "|".join(map(re.escape, dotted)) + r")(?=[.:\"'])")
    for file in python_files(root):
        text = file.read_text(encoding="utf-8", errors="replace")
        for number, line in enumerate(text.splitlines(), 1) if pattern.search(text) else ():
            if pattern.search(line):
                yield f"옛 자리를 글자로 적은 곳: {file.relative_to(root).as_posix()}:{number} — {line.strip()[:110]}"


def python_files(root: Path) -> Iterator[Path]:
    """저장소의 파이썬 파일. 설치한 것 · 만들어 낸 것 · 문서는 뺀다."""
    for part in sorted(root.iterdir()):
        if part.is_file() and part.suffix == ".py":
            yield part
        elif part.is_dir() and part.name not in _SKIPPED and not part.name.startswith("."):
            yield from (f for f in sorted(part.rglob("*.py")) if not _SKIPPED & {*f.relative_to(root).parts})


def every_eye(root: Path, old: Tree, table: Table) -> list[str]:
    """표에 적은 것에서 눈으로 볼 것 모두."""
    paths = list(dict.fromkeys(place.path for place in table.moves))
    modules = [module for path in paths if (module := old.file(path))]
    by_path = {module.path: module for module in modules}
    return list(dict.fromkeys([
        *(line for old_place, new_place in table.moves.items()
          for line in unit_eyes(old_place, new_place, by_path[old_place.path].units[old_place.name], table)),
        *(line for module in modules for line in file_eyes(module, table)),
        *written_names(root, paths),
    ]))
