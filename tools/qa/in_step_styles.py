"""옛 CSS 에 있는 규칙이 새 CSS 에도 있는지 본다. 없는 규칙은 장부에 적힌 것만 일부러 뺀 것으로 친다.

표에 적은 줄 번호는 보지 않고 옛 파일의 규칙을 모두 본다. 옛 파일에 규칙이 더해지면 표의 줄 번호가 밀려서, 새 규칙이 표에서 빠지기 때문이다.
표에 없는 옛 CSS 도 똑같은 규칙이 많은 새 폴더를 찾아 견준다.
"""
from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from functools import lru_cache

from tools.qa.areas import areas_of
from tools.qa.code_tree import Tree
from tools.qa.css_judge import Loaded, Rule, StyleJudge, load
from tools.qa.css_rules import Sheet, Unreadable
from tools.qa.css_table import NewSheet, Pick, StyleTable
from tools.qa.in_step_ledger import LEDGER, MOVES, read_ledger
from tools.qa.in_step_now import Repo, TableFile
from tools.qa.in_step_prints import text_print

CSS = ".css"
NEW = "frontend/"
#: 표에 없는 옛 CSS 는 규칙의 이만큼이 한 새 폴더에 똑같이 있을 때만 옮긴 것으로 본다.
#: 옮긴 파일은 열에 일곱 넘게 같고 옮기지 않은 파일은 거의 0 이다. 낮게 잡아야 옛 파일에 규칙이 많이 더해져도 계속 본다.
MOVED = 0.25
#: 장부의 styles 칸. 옛 파일 → ``조건|고르개`` → 그 고르개에서 새 CSS 에 없는 선언의 지문.
Styles = dict[str, dict[str, list[str]]]
PRINT_LENGTH = 8
#: 규칙 하나를 보여 줄 글자 수. 나머지는 함께 적은 줄 번호로 찾는다.
LINE_LENGTH = 200


@dataclass
class Missing:
    """옛 CSS 파일 하나에서 새 CSS 에 없는 규칙."""

    old: str
    news: list[str]
    rules: list[Rule]


def missing_rules(repo: Repo, folder: str, area: str) -> list[Missing]:
    """구역의 옛 CSS 마다 새 CSS 에 없는 규칙. 새로 만들지 않은 CSS 와, 아직 만들지 않은 새 파일로 마저 옮길 CSS 는 넘어간다.

    Raises:
        Unreadable: CSS 를 읽지 못했다.
    """
    return [*_of_tables(repo.tree, repo.tables(folder)), *_of_others(repo, folder, area)]


def _of_tables(tree: Tree, tables: list[TableFile]) -> list[Missing]:
    """표가 옮긴 옛 CSS."""
    waiting = {_path(line) for table in tables for new, lines in table.waiting.items() if new.endswith(CSS) for line in lines}
    news: dict[str, dict[str, None]] = {}
    for table in tables:
        for new, lines in table.moves.items():
            for line in lines if new.endswith(CSS) else ():
                news.setdefault(_path(line), {})[new] = None
    olds = [old for old in news if old not in waiting and tree.has(old)]
    if not olds:
        return []
    judge = _judge(tree, olds, [*dict.fromkeys(new for old in olds for new in news[old])])
    there = {rule.key for rule in judge.new.rules}
    return [Missing(old, [*news[old]], [rule for rule in judge.old.rules if rule.path == old and rule.key not in there]) for old in olds]


def _path(line: str) -> str:
    """표의 ``파일:줄 범위`` 에서 파일."""
    return line.partition(":")[0]


def _of_others(repo: Repo, folder: str, area: str) -> list[Missing]:
    """어느 표에도 없는 옛 CSS. 똑같은 규칙이 가장 많은 새 폴더로 옮긴 것으로 본다."""
    areas = {path.parent.name: read_ledger(path).area for path in (repo.root / MOVES).glob(f"*/{LEDGER}")} | {folder: area}
    found = []
    for old in _untold(repo):
        keepers = sorted(name for name, its in areas.items() if its in areas_of(old, repo.root))
        if folder not in keepers:
            continue
        rules = _read(repo.tree, [old]).rules
        same = {name: sum(rule.key in sheets.own for rule in rules) for name, sheets in _new_sheets(repo).items()}
        home = max(same, key=same.__getitem__, default="")
        # 장부 여럿이 한 구역을 나눠 맡으면 하나에만 적는다.
        if home and same[home] >= len(rules) * MOVED and folder == (home if home in keepers else keepers[0]):
            sheets = _new_sheets(repo)[home]
            found.append(Missing(old, [f"{NEW}{home}/"], [rule for rule in rules if rule.key not in sheets.every]))
    return found


@lru_cache(maxsize=1)
def _untold(repo: Repo) -> list[str]:
    """어느 표에도 없는 옛 CSS."""
    folders = {path.parent.name for path in (repo.root / MOVES).glob("*/*.json")}
    told = {_path(line) for folder in folders for table in repo.tables(folder) for lines in [*table.moves.values(), *table.waiting.values()] for line in lines}
    return [path for path in repo.product_files if path.endswith(CSS) and not path.startswith(repo.fresh) and path not in told]


@dataclass
class NewSheets:
    """새 폴더 하나의 규칙.

    Attributes:
        own: 폴더 안의 CSS 에 있는 것.
        every: ``main.css`` 가 불러오는 바깥 CSS 의 것까지.
    """

    own: set[tuple[object, ...]]
    every: set[tuple[object, ...]]


@lru_cache(maxsize=1)
def _new_sheets(repo: Repo) -> dict[str, NewSheets]:
    """새 폴더마다의 규칙."""
    paths: dict[str, list[str]] = {}
    for where in sorted((repo.root / NEW).glob(f"*/**/*{CSS}")):
        path = where.relative_to(repo.root).as_posix()
        paths.setdefault(path.split("/")[1], []).append(path)
    found = {}
    for name, its in paths.items():
        rules = _read(repo.tree, sorted(its, key=lambda path: not path.endswith("/main.css"))).rules
        found[name] = NewSheets({rule.key for rule in rules if rule.path in its}, {rule.key for rule in rules})
    return found


def _read(tree: Tree, paths: list[str]) -> Loaded:
    return _whole(load(tree, paths))


def _whole(*sheets: Loaded) -> Loaded:
    """읽지 못한 CSS 가 하나라도 있으면 멈춘다."""
    if broken := {path: why for one in sheets for path, why in one.broken.items()}:
        raise Unreadable("\n".join(f"{path}: {why}" for path, why in broken.items()))
    return sheets[0]


def _judge(tree: Tree, olds: list[str], news: list[str]) -> StyleJudge:
    picks = tuple(Pick(old, Sheet(old, tree.raw(old)), ()) for old in olds)
    judge = StyleJudge(StyleTable(tuple(NewSheet(new, "", picks) for new in news), (), (), (), ()), tree, tree)
    _whole(judge.old, judge.new)
    return judge


def name_of(rule: Rule) -> tuple[str, str]:
    """장부에서 규칙을 부르는 이름과 선언의 지문."""
    return f"{' '.join(rule.conditions)}|{rule.head}", text_print("\n".join(rule.meaning))[:PRINT_LENGTH]


def styles_of(missing: Iterable[Missing]) -> Styles:
    """장부에 적을 모습."""
    styles: Styles = {}
    for one in missing:
        for name, mark in sorted({name_of(rule) for rule in one.rules}):
            styles.setdefault(one.old, {}).setdefault(name, []).append(mark)
    return styles


def unlisted(missing: Iterable[Missing], styles: Styles) -> list[Missing]:
    """장부에 없는 것만 남긴다."""
    return _only(missing, lambda old, rule: not _is_listed(styles, old, rule))


def newly_listed(missing: Iterable[Missing], before: Styles, now: Styles) -> list[Missing]:
    """전에는 장부에 없다가 이번에 적은 것만 남긴다."""
    return _only(missing, lambda old, rule: _is_listed(now, old, rule) and not _is_listed(before, old, rule))


def _is_listed(styles: Styles, old: str, rule: Rule) -> bool:
    name, mark = name_of(rule)
    return mark in styles.get(old, {}).get(name, ())


def _only(missing: Iterable[Missing], is_wanted: Callable[[str, Rule], bool]) -> list[Missing]:
    found = [Missing(one.old, one.news, [rule for rule in one.rules if is_wanted(one.old, rule)]) for one in missing]
    return [one for one in found if one.rules]


def shown(missing: Missing, limit: int | None = None) -> list[str]:
    """사람이 읽을 규칙 목록. ``limit`` 를 넘으면 나머지는 수만 적는다."""
    lines = [f"{missing.old}:{rule.line}  {_line(rule)}" for rule in missing.rules[:limit]]
    rest = len(missing.rules) - len(lines)
    return [*lines, f"그 밖에 {rest}개"] if rest else lines


def _line(rule: Rule) -> str:
    text = f"{' '.join([*rule.conditions, rule.head])} {{ {'; '.join(rule.text)} }}"
    return text if len(text) <= LINE_LENGTH else text[:LINE_LENGTH] + "…"
