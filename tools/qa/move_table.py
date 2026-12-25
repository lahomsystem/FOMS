"""무엇을 어디로 옮기는지 적은 표를 읽는다. 옮기는 도구와 견주는 도구가 같은 표를 쓴다. 쓰는 법은 move_code.py 맨 위에 있다.

여기서는 파이썬 줄만 읽는다. 같은 표에 적은 템플릿은 move_template.py, CSS 는 move_css.py, 화면 스크립트는 move_script.mjs 가 읽는다.
"""
from __future__ import annotations

import json
from collections.abc import Container, Iterator
from dataclasses import dataclass, field
from os.path import normpath
from pathlib import Path
from typing import Any

from tools.qa.code_tree import Tree

KNOWN = {"moves", "keep_calling", "lift_imports", "drop_decorators", "after", "assets", "loads", "leave", "screens"}


@dataclass(frozen=True)
class Place:
    """파일 하나의 이름 하나."""

    path: str
    name: str

    def __str__(self) -> str:
        return f"{self.path}:{self.name}"


@dataclass(frozen=True)
class Table:
    """옮길 표.

    Attributes:
        about: 새 파일 → 맨 위 설명글.
        moves: 옛 자리 → 새 자리. 표에 적은 차례대로다.
        keep_calling: 불러오는 곳을 바꿀 이름(옛 → 새). ``모듈`` 이나 ``모듈:이름``.
        lift_imports: 함수 안의 import 를 파일 위로 올릴지.
        drop_decorators: 옮길 때 떼는 데코레이터. 구역 스위치가 옛 주소에 새 함수를 다니 새 코드에는 주소를 적지 않는다.
        after: 이 표보다 먼저 옮긴 표. 그 표의 앞 표까지 모두다.
        moved_before: 앞 표들이 옮긴 이름. 옛 자리 → 새 자리.
        made_before: 앞 표들이 만든 새 파일.
    """

    about: dict[str, str]
    moves: dict[Place, Place]
    keep_calling: dict[str, str]
    lift_imports: bool = False
    drop_decorators: tuple[str, ...] = ()
    after: tuple[Path, ...] = ()
    moved_before: dict[Place, Place] = field(default_factory=dict)
    made_before: frozenset[str] = frozenset()

    def home(self, place: Place) -> Place | None:
        """이 이름의 새 자리. 이 표도 앞 표도 옮기지 않았으면 None.

        앞 표의 옛 파일에 이름만 남긴 뒤에는 옛 이름을 따라가도 바로 새 자리가 나온다. 그때는 그 자리를 그대로 준다.
        """
        return self.moves.get(place) or self.moved_before.get(place) or (place if place.path in self.made_before else None)

    def redirect(self, dotted: str) -> str:
        """불러오는 곳을 바꾸기로 한 이름이면 새 이름, 아니면 빈 글. 둘 다 점으로 이은 이름이다."""
        for before, after in self.keep_calling.items():
            start = before.replace(":", ".")
            if dotted == start or dotted.startswith(f"{start}."):
                return after.replace(":", ".") + dotted[len(start):]
        return ""


class TableError(ValueError):
    """표가 틀렸다. 글에 틀린 것을 모두 적는다."""


def read_table(path: Path, old: Tree, gone: list[Place] | None = None, only: Container[str] | None = None) -> Table:
    """표에서 파이썬 줄을 읽고, 적은 이름이 옛 코드에 모두 있는지 본다. 스크립트 줄은 move_script.mjs 의 몫이다.

    ``gone`` 을 주면 옛 코드에 없는 이름은 틀렸다고 하지 않고 거기에 담는다.
    ``only`` 를 주면 그 새 파일로 옮기는 줄만 읽는다.

    Raises:
        TableError: 모르는 칸이 있거나, 없는 이름이거나, 한 이름을 두 번 적었거나, 앞 표가 틀렸다.
    """
    data = _opened(path)
    wrong = [f"모르는 칸: {name}" for name in data.keys() - KNOWN]
    after = tables_before(path)
    moved_before = _moved_before(after, old, wrong)
    moves: dict[Place, Place] = {}
    missing: list[Place] = []
    for place, new in _pairs(data, old, only):
        module = old.file(place.path)
        if not module or place.name not in module.units:
            missing.append(place)
            continue
        if place in moves:
            wrong.append(f"두 번 적은 이름: {place}")
        if place in moved_before:
            wrong.append(f"앞 표가 이미 옮긴 이름: {place} → {moved_before[place]}")
        moves[place] = new
    if gone is None:
        wrong += [f"옛 파일에 없는 이름: {place}" if old.has(place.path) else f"옛 파일이 없음: {place.path}" for place in missing]
    else:
        gone += missing
    taken = list(moves.values())
    wrong += [f"새 자리가 겹침: {place}" for place in dict.fromkeys(taken) if taken.count(place) > 1]
    if wrong:
        raise TableError("\n".join(wrong))
    about = {new: part.get("about", "") for new, part in data["moves"].items() if _is_python(new, only)}
    return Table(about, moves, data.get("keep_calling", {}), bool(data.get("lift_imports")), tuple(data.get("drop_decorators", ())),
                 tuple(after), moved_before, frozenset(place.path for place in moved_before.values()))


def tables_before(path: Path) -> list[Path]:
    """이 표의 앞 표. 앞 표의 앞 표까지, 먼저 옮긴 것부터 준다.

    Raises:
        TableError: 앞 표가 없거나 틀렸다, 앞 표를 따라가면 제자리로 돌아온다.
    """
    found: list[Path] = []
    _follow(Path(normpath(path)), (), found)
    return found[:-1]


def _follow(path: Path, way: tuple[Path, ...], found: list[Path]) -> None:
    if path in way:
        names = [f"{one.parent.name}/{one.name}" for one in (*way[way.index(path):], path)]
        raise TableError(f"앞 표가 서로 물려 있어 무엇을 먼저 옮길지 정할 수 없습니다: {' → '.join(names)}")
    if path in found:
        return
    for name in _opened(path, "앞 표" if way else "표").get("after", []):
        _follow(Path(normpath(path.parent / name)), (*way, path), found)
    found.append(path)


def _opened(path: Path, what: str = "표") -> dict[str, Any]:
    """표의 글. 칸이 모두 제 꼴인지 본다."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        for new, part in data["moves"].items():
            if new.endswith(".py"):
                [*part["from"], part.get("about")]
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as err:
        raise TableError(f"{what}를 읽지 못했습니다: {path} ({err!r})") from err
    after = data.get("after", [])
    if not isinstance(after, list) or not all(isinstance(name, str) for name in after):
        raise TableError(f'after 에는 앞 표를 ["앞 표.json"] 꼴로 적어야 합니다: {path}')
    return data


def _moved_before(tables: list[Path], old: Tree, wrong: list[str]) -> dict[Place, Place]:
    """앞 표들이 옮긴 이름. 그 옛 이름은 벌써 지웠을 수도 있어, 없어도 틀렸다고 하지 않는다."""
    moved: dict[Place, Place] = {}
    for table in tables:
        for place, new in _pairs(_opened(table), old):
            if moved.setdefault(place, new) != new:
                wrong.append(f"앞 표 둘이 함께 옮긴 이름: {place} → {moved[place]}, {new}")
    return moved


def _is_python(new: str, only: Container[str] | None) -> bool:
    return new.endswith(".py") and (only is None or new in only)


def _pairs(data: dict[str, Any], old: Tree, only: Container[str] | None = None) -> Iterator[tuple[Place, Place]]:
    """``파일:이름`` · ``파일:이름 as 새이름`` · ``파일:*`` 줄마다 (옛 자리, 새 자리)."""
    for new, line in ((new, line) for new, part in data["moves"].items() if _is_python(new, only) for line in part["from"]):
        path, _, rest = line.partition(":")
        name, _, alias = (part.strip() for part in rest.partition(" as "))
        module = old.file(path) if name == "*" else None
        if module:
            yield from ((Place(path, each), Place(new, each)) for each in module.units)
        else:
            yield Place(path, name), Place(new, alias or name)
