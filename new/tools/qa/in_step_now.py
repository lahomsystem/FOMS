"""지금 저장소에서 옛 코드와 새 코드를 견줘, 장부에 적을 모습으로 만든다."""
from __future__ import annotations

import json
import shutil
import subprocess
from collections.abc import Callable
from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path

from tools.qa.areas import areas_of, is_product, tracked
from tools.qa.code_tree import Tree
from tools.qa.in_step_ledger import MOVES, NOT_TABLES, Seen, SeenTable
from tools.qa.in_step_prints import WHOLE, dropped_decorators, file_print, name_print, text_id, text_print
from tools.qa.move_table import Place, Table, TableError, read_table
from tools.qa.old_callers import dotted_of
from tools.qa.same_code import CALLS, Judge

TOOLS = Path(__file__).resolve().parent
SCRIPTS = (".ts", ".js", ".mjs")
#: 여기서 견주지 않는 새 파일. same_template.py 와 same_css.py 가 견준다. 그 옛 파일이 바뀌면 다른 옛 파일처럼 알린다.
SHEETS = (".html", ".css")
#: 새 화면 스크립트가 사는 곳. 여기서 옮긴 줄은 옛 코드가 아니라서 보지 않는다. in_step_script.mjs 의 NEW_SCRIPTS 와 같다.
NEW_SCRIPTS = "frontend/"
#: 새 코드가 사는 곳. 여기에 구역마다 ``templates/<새 구역 폴더>/`` 가 더해진다.
FRESH = ("foms/areas/", "foms/core/", NEW_SCRIPTS)
#: 몸을 여기로 옮기고 나면 옛 파일에는 이름만 남긴다(leave_names.py). 코드가 한 벌뿐이라 견줄 것이 없다.
ONE_BODY = "foms/core/"
#: 옛 파일이 새 모듈을 통째로 가리킬 때 leave_names.py 가 적는 글.
POINTS_WHOLE = "sys.modules[__name__] = "
#: 옛 파일에 있어도 새 자리의 것을 내주기만 하는 이름
HANDS_ON = frozenset({"__all__", "__getattr__"})


class NoNode(RuntimeError):
    """node 나 ``node_modules`` 가 없어 화면 스크립트를 견줄 수 없다."""


def key_of(old: object, new: object) -> str:
    """장부에서 한 짝을 부르는 이름."""
    return f"{old} → {new}"


def ask_node(root: Path, *args: str | Path) -> dict:
    """화면 스크립트를 견주는 도구에게 묻는다.

    Raises:
        NoNode: node 나 vite 가 없다.
        TableError: 표가 틀렸다.
    """
    node = shutil.which("node")
    if not node or not (TOOLS.parents[1] / "node_modules" / "vite").is_dir():
        raise NoNode
    done = subprocess.run([node, str(TOOLS / "in_step_script.mjs"), *map(str, args)], cwd=root, capture_output=True, encoding="utf-8", check=False)
    if done.returncode:
        raise TableError(done.stderr.strip())
    return json.loads(done.stdout)


@dataclass
class TableFile:
    """옮길 표 파일 하나.

    Attributes:
        moves: 이미 있는 새 파일 → 거기로 옮기는 줄.
        pages: 템플릿 안의 스크립트를 옮긴 표이면, 새 스크립트가 ``data-*`` 를 읽는 새 템플릿.
        waiting: 아직 만들지 않은 새 파일 → 거기로 옮길 줄.
        settled: 몸이 바탕의 새 파일에만 남아 견줄 것이 없는 줄. 새 파일 → 줄.
        is_broken: 읽을 수 없는 표인가.
    """

    path: Path
    moves: dict[str, list[str]] = field(default_factory=dict)
    waiting: dict[str, list[str]] = field(default_factory=dict)
    settled: dict[str, list[str]] = field(default_factory=dict)
    pages: list[str] = field(default_factory=list)
    is_broken: bool = False

    @property
    def name(self) -> str:
        return self.path.stem

    @property
    def scripts(self) -> list[str]:
        """이 표에서 화면 스크립트를 견줄 때 읽는 파일."""
        return [*dict.fromkeys([*self.sources(*SCRIPTS).values(), *(new for new in self.moves if new.endswith(SCRIPTS)), *self.pages])]

    @property
    def compared(self) -> set[str]:
        """이미 있는 새 파일 가운데 여기서 견주는 것."""
        return {new for new in self.moves if not new.endswith(SHEETS)}

    @property
    def lines(self) -> set[tuple[str, str]]:
        """이미 있는 새 파일로 옮기는 (새 파일, 줄)."""
        return {(new, line) for new, lines in self.moves.items() for line in lines}

    def sources(self, *endings: str) -> dict[str, str]:
        """이미 옮긴 줄 → 그 옛 파일. 새 파일이 이 확장자로 끝나는 것만."""
        return _sources(self.moves, endings)

    def planned(self, *endings: str) -> dict[str, str]:
        """아직 옮기지 않은 줄과 견줄 것이 없는 줄까지 넣은 ``sources``."""
        return _sources(self.moves, endings) | _sources(self.waiting, endings) | _sources(self.settled, endings)


def _sources(moves: dict[str, list[str]], endings: tuple[str, ...]) -> dict[str, str]:
    # 템플릿 안의 스크립트는 "templates/x.html#2:이름" 으로 적는다.
    return {line: line.partition(":")[0].partition("#")[0] for new, lines in moves.items() if new.endswith(endings) for line in lines}


class Repo:
    """지금 폴더. 한 번 읽은 것은 다시 읽지 않는다."""

    def __init__(self, root: Path) -> None:
        self.root, self.tree = root, Tree(root)
        self._ids: dict[str, str] = {}

    @cached_property
    def product_files(self) -> list[str]:
        return [path for path in tracked(self.root) if is_product(path) and (self.root / path).is_file()]

    @cached_property
    def fresh(self) -> tuple[str, ...]:
        """새 코드 폴더."""
        areas = self.root / "foms/areas"
        return (*FRESH, *(f"templates/{folder.name}/" for folder in areas.glob("*") if folder.is_dir()))

    def text_id(self, path: str) -> str:
        """파일의 글 지문. 없는 파일이면 빈 글."""
        if path not in self._ids:
            where = self.root / path
            self._ids[path] = text_id(where.read_bytes()) if where.is_file() else ""
        return self._ids[path]

    def old_files(self, area: str, known: dict[str, list[str]]) -> list[str]:
        """이 구역의 옛 파일. 장부에 있던 파일은 새 폴더와 이름이 겹쳐도 옛 파일이다."""
        return [path for path in self.product_files if area in areas_of(path, self.root) and (path in known or not path.startswith(self.fresh))]

    def tables(self, folder: str) -> list[TableFile]:
        """구역의 옮길 표."""
        return [_table_file(self.root, path, self.has_one_body)
                for path in sorted((self.root / MOVES / folder).glob("*.json")) if not path.name.endswith(NOT_TABLES)]

    def has_one_body(self, line: str, new: str) -> bool:
        """이 줄의 옛 이름이 바탕의 새 파일을 가리키기만 하는가."""
        path, _, name = _old_name(line).partition(":")
        old = self.tree.file(path) if new.startswith(ONE_BODY) and new.endswith(".py") else None
        if old is None:
            return False
        if source := old.imports.get(name):
            return source.module == dotted_of(new)
        has_own = bool(old.units.keys() - HANDS_ON)
        leads_there = any(f"{source.module}.".startswith(dotted_of(ONE_BODY)) for source in old.imports.values())
        return leads_there and not has_own and (name == WHOLE or POINTS_WHOLE in self.tree.raw(path))


def _old_name(line: str) -> str:
    """표의 줄에서 옛 자리만. 새 이름을 함께 적은 줄은 ``옛 파일:옛 이름 as 새 이름`` 꼴이다."""
    return line.partition(" as ")[0].strip()


def working(tables: list[TableFile]) -> list[TableFile]:
    """지금 견줄 표. 새 파일이 하나도 없는 표와, 줄이 모두 더 작은 표들에 있는 합본은 뺀다."""
    known: set[tuple[str, str]] = set()
    chosen = []
    for table in sorted(tables, key=lambda one: (len(one.lines), len(one.waiting), one.name)):
        if table.is_broken or not table.lines <= known:
            chosen.append(table)
            known |= table.lines
    return sorted(chosen, key=lambda one: one.name)


def _table_file(root: Path, path: Path, is_settled: Callable[[str, str], bool]) -> TableFile:
    try:
        found = json.loads(path.read_text(encoding="utf-8"))
        written = {new: list(part["from"]) for new, part in found["moves"].items()}
        settled = {new: lines for new, every in written.items() if (lines := [line for line in every if is_settled(line, new)])}
        moves = {new: lines for new, every in written.items()
                 if (lines := [line for line in every if not line.startswith(NEW_SCRIPTS) and line not in settled.get(new, ())])}
        there = {new for new in moves if (root / new).is_file()}
        table = TableFile(path, {new: moves[new] for new in moves if new in there}, {new: moves[new] for new in moves if new not in there}, settled)
        if any(old.endswith(".html") for old in table.sources(*SCRIPTS).values()):
            table.pages = _pages(root, [*written, *found.get("screens", [])])
        return table
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        # 왜 틀렸는지는 표를 견줄 때 read_table 이 알린다.
        return TableFile(path, is_broken=True)


def _pages(root: Path, names: list[str]) -> list[str]:
    """이미 있는 새 템플릿. ``screens`` 에는 ``*`` 도 쓸 수 있다."""
    return sorted({page.relative_to(root).as_posix() for name in names if name.endswith(".html") for page in root.glob(name)})


def look_at_table(repo: Repo, table: TableFile, others: list[TableFile], missing: list[Place], before: SeenTable | None = None) -> SeenTable:
    """표 하나를 견준다. 옛 코드에 없는 이름은 ``missing`` 에 담는다.

    ``before`` 를 주면 그 뒤로 바뀌지 않은 화면 스크립트는 다시 견주지 않고 그대로 가져온다.

    Raises:
        TableError: 표가 틀렸다.
        NoNode: 화면 스크립트가 든 표인데 node 가 없다.
    """
    tree = repo.tree
    seen = SeenTable(repo.text_id(table.path.relative_to(repo.root).as_posix()))
    absent: list[Place] = []
    moves = read_table(table.path, tree, absent, table.moves)
    settled = {_old_name(line) for lines in table.settled.values() for line in lines}
    missing += [place for place in absent if str(place) not in settled]
    _look_at_python(moves, tree, seen)
    if before and before.text == seen.text and not changed_scripts(repo, table, before):
        seen.pairs |= {key: pair for key, pair in before.pairs.items() if key.partition(" → ")[2].partition(":")[0].endswith(SCRIPTS)}
        seen.rest = before.rest
    elif table.scripts:
        _look_at_scripts(repo, table, others, seen)
    seen.reads = {path: repo.text_id(path) for path in [*tree.opened, *table.scripts, *(path.relative_to(repo.root).as_posix() for path in moves.after)]}
    return seen


def changed_scripts(repo: Repo, table: TableFile, before: SeenTable) -> list[str]:
    """장부에 적은 뒤로 바뀐 화면 스크립트."""
    return [path for path in table.scripts if before.reads.get(path) != repo.text_id(path)]


def _look_at_python(table: Table, tree: Tree, seen: SeenTable) -> None:
    judge = Judge(table, tree, tree)
    for pair, result in judge.every_pair().items():
        old, new = pair
        calls = {name: key_of(*needed) if needed else "" for name, needed in judge.unproven(pair).items()} if result.verdict == CALLS else {}
        seen.pairs[key_of(old, new)] = Seen(name_print(tree, old), name_print(tree, new), result.verdict, calls,
                                           dropped_decorators(tree, old, table.drop_decorators), table.moves.get(old) != new)


def _look_at_scripts(repo: Repo, table: TableFile, others: list[TableFile], seen: SeenTable) -> None:
    found = ask_node(repo.root, "compare", table.path, *(other.path for other in others if other.planned(*SCRIPTS)))
    for pair in found["pairs"]:
        seen.pairs[key_of(pair["old"], pair["new"])] = Seen(
            text_print(pair["old_text"]), text_print(pair["new_text"]) if pair["new_text"] else "", pair["verdict"], dict.fromkeys(pair["calls"], ""))
    seen.rest = {path: text_print(text) for path, text in found["rest"].items()}


def moved_names(tables: list[TableFile]) -> dict[str, frozenset[str]]:
    """옛 파이썬 파일마다 표에 적힌 이름. 아직 옮기지 않은 줄도 넣는다. 옮길 때 그때의 옛 코드를 가져가니 미리 볼 일이 없다."""
    names: dict[str, set[str]] = {}
    for table in tables:
        for line, path in table.planned(".py").items():
            names.setdefault(path, set()).add(_old_name(line).partition(":")[2])
    return {path: frozenset(found) for path, found in names.items()}


def planned_scripts(tables: list[TableFile]) -> set[str]:
    """표에 나오는 옛 스크립트. 표에 없는 부분까지 표가 본다. 템플릿은 스크립트 말고도 볼 것이 있어 넣지 않는다."""
    return {path for table in tables for path in table.planned(*SCRIPTS).values() if not path.endswith(SHEETS)}


def look_at_file(repo: Repo, path: str, moved: frozenset[str]) -> list[str]:
    """옛 파일 하나를 장부에 적을 모습. ``moved`` 는 이 파일에서 표에 적힌 이름이다."""
    return [repo.text_id(path), file_print(repo.tree, path, moved), *sorted(moved)]
