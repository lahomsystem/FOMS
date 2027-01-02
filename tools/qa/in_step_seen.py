"""지금의 옛 코드를 '본 것'으로 장부에 적는다."""
from __future__ import annotations

from pathlib import Path

from tools.qa.areas import AREAS, SHARED
from tools.qa.css_rules import Unreadable
from tools.qa.in_step_gaps import INSTALL, REWRITTEN, AreaLook, Gap, grade
from tools.qa.in_step_ledger import LEDGER, MOVES, NO_AREA, NOT_TABLES, Ledger, SeenTable, read_ledger, write_ledger
from tools.qa.in_step_now import NoNode, Repo, look_at_file, look_at_table, moved_names, planned_scripts, working
from tools.qa.in_step_styles import Missing, missing_rules, newly_listed, styles_of
from tools.qa.move_table import Place, TableError


class Refused(RuntimeError):
    """하지 않고 멈춘다. 글에 까닭과 할 일을 적는다."""


def ledger_path(root: Path, folder: str) -> Path:
    """구역 폴더의 장부."""
    return root / MOVES / folder / LEDGER


def folder_of(root: Path, name: str) -> tuple[str, list[str]]:
    """명령에 적은 구역 폴더 · 구역 이름 · 표를 (구역 폴더, 표 이름)으로.

    Raises:
        Refused: 그런 구역이나 표가 없다.
    """
    path = Path(name)
    if path.suffix == ".json":
        found = next((where for where in (path, root / path) if where.is_file()), None)
        if not found or path.name.endswith(NOT_TABLES):
            raise Refused(f"옮길 표가 아닙니다: {name}")
        return found.resolve().parent.name, [path.stem]
    ledgers = {where.parent.name: read_ledger(where).area for where in (root / MOVES).glob(f"*/{LEDGER}")}
    return next((folder for folder, area in ledgers.items() if area == name), path.name), []


class Book:
    """구역 하나의 장부를 고쳐 쓴다.

    Attributes:
        left_out: ``write`` 가 이번에 처음 적은, 새 CSS 에 없는 규칙.
    """

    def __init__(self, root: Path, folder: str, area: str = "") -> None:
        """장부를 연다. 처음 만들거나 구역을 바꿀 때 ``area`` 에 areas.py 의 구역 이름을 준다.

        Raises:
            Refused: 장부가 없는데 구역 이름을 안 적었거나, 그런 구역이 없다.
        """
        self.root, self.folder, self.path = root, folder, ledger_path(root, folder)
        names = [*dict.fromkeys(name for name, _ in AREAS), SHARED, NO_AREA]
        self.ledger = read_ledger(self.path) if self.path.is_file() else Ledger(area)
        self.ledger.area = area or self.ledger.area
        self.left_out: list[Missing] = []
        if self.ledger.area not in names:
            raise Refused((f"그런 구역이 없습니다: {area}\n" if area else f"아직 장부가 없는 구역입니다: {folder}\n") + "구역 이름을 이렇게 적으십시오: "
                          f'in_step.py seen {folder} --area "<구역 이름>"\n구역 이름: {", ".join(names)}\n'
                          f"{NO_AREA} 은 foms/core 나 frontend/shell 처럼 구역이 아닌 폴더에 씁니다. 표에 적힌 것만 봅니다.")

    def fresh(self) -> Ledger:
        """지금 모습을 통째로 잰 장부.

        Raises:
            Refused: 표나 CSS 가 틀렸거나, node 가 없어 화면 스크립트를 견줄 수 없다.
        """
        repo = Repo(self.root)
        every = repo.tables(self.folder)
        tables = working(every)
        same = all(table.name in self.ledger.tables and self.ledger.tables[table.name].text == repo.text_id(table.path.relative_to(self.root).as_posix())
                   for table in tables)
        now, missing = Ledger(self.ledger.area), list[Place]()
        for table in tables:
            before = self.ledger.tables.get(table.name) if same else None
            try:
                # 표마다 새로 읽어야 그 표가 읽은 파일만 남는다.
                now.tables[table.name] = look_at_table(Repo(self.root), table, [other for other in every if other is not table], missing, before)
            except TableError as err:
                raise Refused(f"옮길 표가 틀렸습니다: {table.path}\n{err}") from err
            except NoNode as err:
                raise Refused(f"화면 스크립트가 든 표인데 node 나 node_modules 가 없어 견주지 못했습니다: {table.path}\n{INSTALL}") from err
        if missing:
            raise Refused("표에는 있는데 옛 코드에 없는 이름이 있습니다. 새 코드에서도 지우고 표에서 그 줄을 뺀 뒤 다시 돌리십시오.\n"
                          + "\n".join(f"  {place}" for place in missing))
        moved, scripts = moved_names(every), planned_scripts(every)
        for path in repo.old_files(self.ledger.area, self.ledger.files):
            if path not in scripts:
                now.files[path] = look_at_file(repo, path, moved.get(path, frozenset()))
        now.styles = styles_of(self._missing_rules())
        return now

    def _missing_rules(self) -> list[Missing]:
        repo = Repo(self.root)
        try:
            return missing_rules(repo.tree, repo.tables(self.folder))
        except Unreadable as err:
            raise Refused(f"CSS 를 읽지 못해 옛것과 새것을 견주지 못했습니다.\n{err}") from err

    def write(self, names: list[str]) -> tuple[list[str], list[Gap]]:
        """장부에 적는다. ``names`` 를 주면 그것만 적는다. (새로 '다름'으로 적은 것, 남은 어긋난 곳)을 준다.

        Raises:
            Refused: 지금 모습을 잴 수 없거나, 모르는 이름이다. 장부는 그대로 둔다.
        """
        now, before = self.fresh(), read_ledger(self.path) if self.path.is_file() else Ledger(self.ledger.area)
        if names:
            unknown = [name for name in names if not take(self.ledger, now, name)]
            if unknown:
                raise Refused("장부에 적을 것이 없는 이름입니다: " + " · ".join(unknown) + "\n새 파일이 아직 없는 표와, 줄이 모두 다른 표에 있는 합본은 적지 않아도 됩니다.")
        else:
            self.ledger = now
        gaps = [gap for gap in AreaLook(Repo(self.root), self.folder, self.ledger).gaps() if not gap.only_ledger]
        # 어긋난 곳이 없으면 읽은 파일의 지문까지 새로 적어, 다음부터 빨리 끝나게 한다.
        self.ledger = self.ledger if gaps else now
        write_ledger(self.path, self.ledger)
        self.left_out = newly_listed(self._missing_rules(), before.styles, self.ledger.styles)
        return newly_different(before, self.ledger), gaps


def absent(ledger: Ledger, keys: list[str]) -> list[str]:
    """새 파일에 없는 이름의 짝."""
    return [key for key in keys if any(key in table.pairs and not table.pairs[key].new for table in ledger.tables.values())]


def newly_different(before: Ledger, now: Ledger) -> list[str]:
    """이번에 처음 '다름'으로 적은 짝."""
    known = {key for table in before.tables.values() for key, pair in table.pairs.items() if grade(pair) == REWRITTEN}
    return sorted({key for table in now.tables.values() for key, pair in table.pairs.items() if grade(pair) == REWRITTEN} - known)


def take(ledger: Ledger, now: Ledger, name: str) -> bool:
    """이름 하나의 지금 모습을 장부로 옮긴다. 표 이름 · 옛 파일 · 짝 · 옛 자리 · 새 자리 · 함수 이름을 알아듣는다."""
    # CSS 는 파일 자체와 빠진 규칙을 따로 적으므로 셋을 모두 옮긴다.
    if any([_move(ledger.tables, now.tables, name), _move(ledger.files, now.files, name), _move(ledger.styles, now.styles, name)]):
        return True
    rests = [_move(ledger.tables.setdefault(key, SeenTable("")).rest, table.rest, name) for key, table in now.tables.items()]
    if any(rests):
        return True
    found = False
    for table_name, table in now.tables.items():
        kept = ledger.tables.setdefault(table_name, SeenTable("")).pairs
        for key in sorted(kept.keys() | table.pairs.keys()):
            found |= is_named(key, name) and _move(kept, table.pairs, key)
    return found


def _move(kept: dict, now: dict, name: str) -> bool:
    """있으면 옮기고, 없어진 것이면 장부에서도 뺀다. 어느 쪽에도 없으면 False."""
    if name in now:
        kept[name] = now[name]
        return True
    return kept.pop(name, None) is not None


def is_named(key: str, name: str) -> bool:
    """``옛 → 새`` 짝을 이 이름으로 부를 수 있는가."""
    old, _, new = key.partition(" → ")
    return name in {key, old, new, *old.split(":"), *new.split(":")}
