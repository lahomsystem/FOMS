"""무엇을 어디로 옮기는지 적은 표를 읽는다. 옮기는 도구와 견주는 도구가 같은 표를 쓴다. 쓰는 법은 move_code.py 맨 위에 있다.

여기서는 파이썬 줄만 읽는다. 같은 표에 적은 템플릿은 move_template.py, CSS 는 move_css.py, 화면 스크립트는 move_script.mjs 가 읽는다.
"""
from __future__ import annotations

import json
from collections.abc import Container
from dataclasses import dataclass
from pathlib import Path

from tools.qa.code_tree import Tree

KNOWN = {"moves", "keep_calling", "lift_imports", "drop_decorators", "assets", "loads", "leave", "screens"}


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
    """

    about: dict[str, str]
    moves: dict[Place, Place]
    keep_calling: dict[str, str]
    lift_imports: bool = False
    drop_decorators: tuple[str, ...] = ()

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
        TableError: 모르는 칸이 있거나, 없는 이름이거나, 한 이름을 두 번 적었다.
    """
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        python = {new: part for new, part in data["moves"].items() if new.endswith(".py") and (only is None or new in only)}
        wanted = [(new, line) for new, part in python.items() for line in part["from"]]
        about = {new: part.get("about", "") for new, part in python.items()}
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as err:
        raise TableError(f"표를 읽지 못했습니다: {err!r}") from err
    wrong = [f"모르는 칸: {name}" for name in data.keys() - KNOWN]
    moves: dict[Place, Place] = {}
    missing: list[Place] = []
    for new, line in wanted:
        for before, after in _pairs(line, new, old, missing):
            if before in moves:
                wrong.append(f"두 번 적은 이름: {before}")
            moves[before] = after
    if gone is None:
        wrong += [f"옛 파일에 없는 이름: {place}" if old.has(place.path) else f"옛 파일이 없음: {place.path}" for place in missing]
    else:
        gone += missing
    taken = list(moves.values())
    wrong += [f"새 자리가 겹침: {place}" for place in dict.fromkeys(taken) if taken.count(place) > 1]
    if wrong:
        raise TableError("\n".join(wrong))
    return Table(about, moves, data.get("keep_calling", {}), bool(data.get("lift_imports")), tuple(data.get("drop_decorators", ())))


def _pairs(line: str, new: str, old: Tree, missing: list[Place]) -> list[tuple[Place, Place]]:
    """``파일:이름`` · ``파일:이름 as 새이름`` · ``파일:*`` 한 줄을 (옛 자리, 새 자리)로."""
    path, _, rest = line.partition(":")
    name, _, alias = (part.strip() for part in rest.partition(" as "))
    module = old.file(path)
    if module and name == "*":
        return [(Place(path, each), Place(new, each)) for each in module.units]
    if not module or name not in module.units:
        missing.append(Place(path, name))
        return []
    return [(Place(path, name), Place(new, alias or name))]
