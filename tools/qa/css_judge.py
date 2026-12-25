"""옮긴 CSS 를 옛것과 규칙마다 견준다. same_css.py 와 move_css.py 가 함께 쓴다."""
from __future__ import annotations

import re
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass, field

from tools.qa.code_tree import Tree
from tools.qa.css_order import Styled, swaps
from tools.qa.css_rules import Node, Sheet, Unreadable, squeeze
from tools.qa.css_table import Pick, StyleTable
from tools.qa.css_write import ELSEWHERE, URL, file_of
from tools.qa.template_judge import DECLARED, DIFFERENT, GONE, NEW, REORDERED, Result

_IMPORT = re.compile(r"""@import (?:url\()?\s*(['"]?)(?P<path>[^'"()\s]+)\1\s*\)?(?P<rest>.*)""", re.I)


@dataclass(eq=False)
class Rule:
    """규칙 하나와 그것이 있는 자리. ``urls`` 를 푼 선언(``meaning``)으로 견주고, 글자(``text``)는 따로 본다."""

    path: str
    line: int
    conditions: tuple[str, ...]
    head: str
    text: tuple[str, ...]
    meaning: tuple[str, ...]
    size: int
    node: Node

    @property
    def key(self) -> tuple[object, ...]:
        return self.conditions, self.head, self.meaning

    def __str__(self) -> str:
        where = " ".join(self.conditions)
        return f"{where + ' ' if where else ''}{_short(self.head)} ({self.path}:{self.line})"


@dataclass
class Loaded:
    """한쪽 화면이 싣는 규칙. 싣는 차례대로다."""

    rules: list[Rule] = field(default_factory=list)
    paths: list[str] = field(default_factory=list)
    broken: dict[str, str] = field(default_factory=dict)


def _short(text: str, limit: int = 70) -> str:
    return text if len(text) <= limit else text[:limit] + "…"


def rules_of(sheet: Sheet) -> Iterator[Rule]:
    """파일의 규칙. 길은 가리키는 파일로 풀어 ``static/…`` 꼴로 견준다."""
    for node in sheet.rules():
        first, last = sheet.lines(node)
        text = sheet.declarations(node)
        yield Rule(sheet.path, first, node.conditions(), node.head, text, tuple(_resolved(line, sheet.path) for line in text), last - first + 1, node)


def _resolved(line: str, path: str) -> str:
    def swap(found: re.Match[str]) -> str:
        url = found["path"]
        if ELSEWHERE.match(url):
            return f'url("{url.removeprefix("/") if url.startswith("/static/") else url}")'
        tail = url[len(re.split(r"[?#]", url)[0]):]
        return f'url("{file_of(url, path)}{tail}")'

    return URL.sub(swap, line)


def load(tree: Tree, paths: Iterable[str]) -> Loaded:
    """파일을 차례대로 읽는다. ``@import`` 는 그 자리에 펼친다."""
    found = Loaded()
    for path in paths:
        if path not in found.paths:
            _open(tree, path, found, ())
    return found


def _open(tree: Tree, path: str, found: Loaded, holders: tuple[str, ...]) -> None:
    found.paths.append(path)
    try:
        if path in holders:
            raise Unreadable(f"@import 가 돌고 돎: {' → '.join([*holders, path])}")
        if not tree.has(path):
            raise Unreadable(f"파일이 없음: {path}")
        sheet = Sheet(path, tree.raw(path))
        calls = _imports(sheet)
    except Unreadable as err:
        found.broken[path] = str(err)
        return
    for call in calls:
        _open(tree, call, found, (*holders, path))
    found.rules += [rule for rule in rules_of(sheet) if not rule.head.lower().startswith(("@import", "@charset"))]


def _imports(sheet: Sheet) -> list[str]:
    """맨 위의 ``@import`` 가 부르는 파일."""
    found, others = [], False
    for node in sheet.nodes:
        call = _IMPORT.fullmatch(node.head)
        if not call:
            others = others or not node.head.lower().startswith(("@charset", "@layer")) and bool(node.head)
            continue
        if others:
            raise Unreadable(f"규칙 뒤에 적은 @import 는 듣지 않음: {sheet.path}:{sheet.line(node.at)}")
        if squeeze(call["rest"]) or ELSEWHERE.match(call["path"]):
            raise Unreadable(f"조건이나 바깥 주소가 든 @import 는 견주지 못함: {sheet.path}:{sheet.line(node.at)}")
        found.append(file_of(call["path"], sheet.path))
    return found


class StyleJudge:
    """표 한 벌을 견준다."""

    def __init__(self, table: StyleTable, old: Tree, new: Tree) -> None:
        self.table = table
        self.notes = [f"일부러 두고 온 규칙 {count}개" for count in [sum(len(pick.rules) for pick in table.left)] if count]
        self.old = load(old, [*table.old_loads, *(path for path in table.olds if path not in table.old_loads)])
        self.new = load(new, self._new_paths(new))
        self.pairs: dict[Rule, Rule] = {}

    def _new_paths(self, new: Tree) -> list[str]:
        """새 화면이 싣는 차례. 표에 안 적었으면 그 구역의 main.css 를 따른다."""
        wanted = [sheet.path for sheet in self.table.sheets]
        mains = [f"frontend/{area}/main.css" for area in dict.fromkeys(path.split("/")[1] for path in wanted if path.startswith("frontend/"))]
        first = list(self.table.new_loads) or [path for path in mains if new.has(path)]
        reached = load(new, first).paths
        if first:
            self.notes += [f"새 화면이 싣지 않는 파일: {path} ({' · '.join(first)} 에 @import 를 넣을 것)"
                           for path in wanted if path not in reached and new.has(path)]
        return [*first, *(path for path in wanted if path not in reached)]

    def results(self) -> list[Result]:
        """표의 옛 자리마다 하나, 새로 생긴 규칙이 있는 새 파일마다 하나."""
        rules = {(rule.path, rule.node.at): rule for rule in self.old.rules}
        rows = [(sheet.path, pick, [rules[pick.sheet.path, node.at] for node in pick.rules if (pick.sheet.path, node.at) in rules])
                for sheet in self.table.sheets for pick in sheet.picks]
        moved = [rule for _, _, found in rows for rule in found]
        spare = self._match(moved)
        near = self._nearest(moved, spare)
        results = [self._result(path, pick, found, near) for path, pick, found in rows]
        self._orders(results, rows)
        return [*results, *self._broken(), *self._newcomers(spare, near)]

    def _match(self, moved: list[Rule]) -> list[Rule]:
        """뜻이 똑같은 규칙끼리 싣는 차례대로 짝짓고, 짝이 없는 새 규칙을 돌려준다."""
        stays = set(self.old.paths) & set(self.new.paths)
        order = {rule: at for at, rule in enumerate(self.old.rules)}
        waiting: dict[tuple[object, ...], list[Rule]] = defaultdict(list)
        for rule in self.new.rules:
            waiting[(rule.path if rule.path in stays else "", *rule.key)].append(rule)
        kept = [rule for rule in self.old.rules if rule.path in stays]
        for rule in [*kept, *sorted(set(moved) - set(kept), key=order.__getitem__)]:
            same = waiting[(rule.path if rule.path in stays else "", *rule.key)]
            if same:
                self.pairs[rule] = same.pop(0)
        self.notes += [f"새 화면이 옛 파일도 그대로 실음: {path}" for path in self.table.olds if path in stays]
        return [rule for rules in waiting.values() for rule in rules]

    def _nearest(self, moved: list[Rule], spare: list[Rule]) -> dict[Rule, Rule]:
        """짝이 없는 옛 규칙과 하나만 다른 새 규칙. 선언 · 선택자 · 조건 차례로 찾는다."""
        found: dict[Rule, Rule] = {}
        taken: set[Rule] = set()
        likes: tuple[Callable[[Rule], object], ...] = (
            lambda rule: (rule.conditions, rule.head), lambda rule: (rule.conditions, rule.meaning), lambda rule: (rule.head, rule.meaning))
        for like in likes:
            shelf: dict[object, list[Rule]] = defaultdict(list)
            for rule in spare:
                if rule not in taken:
                    shelf[like(rule)].append(rule)
            for rule in moved:
                if rule not in self.pairs and rule not in found and shelf[like(rule)]:
                    found[rule] = shelf[like(rule)].pop(0)
                    taken.add(found[rule])
        return found

    def _result(self, path: str, pick: Pick, rules: list[Rule], near: dict[Rule, Rule]) -> Result:
        result = Result(pick.line, path, lines=sum(rule.size for rule in rules))
        for rule in rules:
            if new := self.pairs.get(rule):
                if new.text != rule.text and [_plain(line) for line in new.text] != [_plain(line) for line in rule.text]:
                    result.worsen(DECLARED, f"url 의 길: {rule} → {new.path}:{new.line}")
            elif rule in near:
                result.worsen(DIFFERENT, f"{rule} → {near[rule].path}:{near[rule].line}", *_changes(rule, near[rule]))
            else:
                result.worsen(GONE, f"새 CSS 에 없는 규칙: {rule}")
        return result

    def _orders(self, results: list[Result], rows: list[tuple[str, Pick, list[Rule]]]) -> None:
        """뒤집힌 짝을 옮긴 규칙이 있는 자리에 적는다."""
        owner = {rule: at for at, (_, _, rules) in enumerate(rows) for rule in rules}
        olds = [rule for rule in self.old.rules if rule in self.pairs]
        at = {rule: number for number, rule in enumerate(self.new.rules)}
        styled = [Styled(str(rule), rule.head, rule.meaning, any(line.lower().startswith("@layer") for line in rule.conditions)) for rule in olds]
        for swap in swaps(styled, [at[self.pairs[rule]] for rule in olds]):
            one, two = olds[swap.before], olds[swap.after]
            place = owner.get(two, owner.get(one))
            if place is None:
                continue
            doubt = "" if swap.sure else " · 한 요소에 둘을 같이 쓸 때만"
            results[place].worsen(REORDERED, f"차례가 뒤집힘: {one} 다음이던 {two} 이 먼저 옴 [{', '.join(swap.names)}]{doubt}")

    def _broken(self) -> list[Result]:
        return [Result("", path, DIFFERENT if "파일이 없음" not in why else GONE, why=[why]) for path, why in self.new.broken.items()]

    def _newcomers(self, spare: list[Rule], near: dict[Rule, Rule]) -> Iterator[Result]:
        """표의 새 파일과 그 폴더에만 있는 규칙."""
        folders = {sheet.path.rpartition("/")[0] for sheet in self.table.sheets}
        found: dict[str, list[Rule]] = defaultdict(list)
        for rule in spare:
            if rule not in near.values() and rule.path not in self.old.paths and rule.path.rpartition("/")[0] in folders:
                found[rule.path].append(rule)
        for path, rules in found.items():
            yield Result("", path, NEW, sum(rule.size for rule in rules), [f"옛것에 없는 규칙: {rule}" for rule in rules])


def _plain(line: str) -> str:
    """따옴표만 다른 url 은 같은 글자로 본다."""
    return URL.sub(lambda found: f"url({found['path']})", line)


def _changes(old: Rule, new: Rule) -> list[str]:
    """두 규칙에서 다른 것. 옛것은 -, 새것은 +."""
    found = []
    if old.conditions != new.conditions:
        found += [f"- 조건 {' '.join(old.conditions) or '없음'}", f"+ 조건 {' '.join(new.conditions) or '없음'}"]
    if old.head != new.head:
        found += [f"- {old.head}", f"+ {new.head}"]
    if old.meaning != new.meaning:
        gone, come = Counter(old.meaning) - Counter(new.meaning), Counter(new.meaning) - Counter(old.meaning)
        found += [f"- {_short(line, 160)}" for line in gone] + [f"+ {_short(line, 160)}" for line in come]
        if not gone and not come:
            found += ["선언의 차례가 다름", f"- {_short('; '.join(old.meaning), 160)}", f"+ {_short('; '.join(new.meaning), 160)}"]
    return found
