"""옮긴 표 여러 장을 한 장으로 읽고, 표 옆에 사람이 적어 둔 까닭도 함께 읽는다.

까닭은 표와 같은 폴더의 ``exceptions.tsv`` 에 한 줄씩 적는다: ``종류<탭>옛 파일:이름<탭>까닭``

    손으로 나눔      도구가 같다고 증명하지 못하지만, 사람이 고치고 시험으로 견준 것
    가짜가 상관없음   시험이 가짜로 바꾸지만 새 코드가 찾지 않아도 괜찮은 이름
"""
from __future__ import annotations

from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from pathlib import Path

from tools.qa.code_tree import Tree
from tools.qa.move_table import Place, Table, TableError, read_table

BY_HAND, NOT_NEEDED = "손으로 나눔", "가짜가 상관없음"
EXCEPTIONS = "exceptions.tsv"


@dataclass
class MovedTables:
    """한 장으로 합친 표.

    Attributes:
        reasons: 종류 → 사람이 까닭을 적어 둔 옛 자리.
    """

    table: Table
    reasons: dict[str, set[Place]] = field(default_factory=lambda: {BY_HAND: set(), NOT_NEEDED: set()})


def read_tables(paths: Iterable[Path], old: Tree) -> MovedTables:
    """표나 표가 든 폴더를 여럿 읽는다.

    Raises:
        TableError: 표가 없거나 틀렸다, 같은 이름이 두 표에 있다, 까닭이 비어 있다.
    """
    files = [file for path in paths for file in (sorted(path.glob("*.json")) if path.is_dir() else [path])]
    if not files:
        raise TableError("읽을 표가 없습니다")
    tables = [read_table(file, old) for file in files]
    moves: dict[Place, Place] = {}
    for table in tables:
        if twice := moves.keys() & table.moves.keys():
            raise TableError("두 표에 함께 적은 이름: " + ", ".join(sorted(map(str, twice))))
        moves |= table.moves
    whole = Table(
        about={new: about for table in tables for new, about in table.about.items()},
        moves=moves,
        keep_calling={before: after for table in tables for before, after in table.keep_calling.items()},
        lift_imports=any(table.lift_imports for table in tables),
        drop_decorators=tuple({name for table in tables for name in table.drop_decorators}),
    )
    moved = MovedTables(whole)
    for file in dict.fromkeys(file.parent / EXCEPTIONS for file in files):
        for kind, place in _reasons(file) if file.is_file() else ():
            moved.reasons[kind].add(place)
    return moved


def _reasons(file: Path) -> Iterator[tuple[str, Place]]:
    for number, line in enumerate(file.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip() or line.startswith("#"):
            continue
        kind, place, why = [*(part.strip() for part in line.split("\t")), "", "", ""][:3]
        path, _, name = place.partition(":")
        if kind not in (BY_HAND, NOT_NEEDED) or not name or not why:
            raise TableError(f"{file.name}:{number} 는 '종류 · 옛 파일:이름 · 까닭'을 탭으로 나눠 적어야 합니다: {line}")
        yield kind, Place(path, name)
