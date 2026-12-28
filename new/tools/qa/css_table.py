"""옮길 표에서 CSS 줄만 읽는다. 옮기는 도구와 견주는 도구가 함께 쓴다. 쓰는 법은 move_css.py 맨 위에 있다."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

from tools.qa.code_tree import Tree
from tools.qa.css_rules import Node, Sheet, Unreadable, selector, squeeze
from tools.qa.move_table import KNOWN, TableError

_LINE = re.compile(r"(?P<path>[^:]+?\.css)(?::(?P<rest>.+))?", re.S)
_RANGE = re.compile(r"(\d+)-(\d+)")


@dataclass(frozen=True)
class Pick:
    """표의 ``from`` 한 줄이 고른 규칙. ``rules`` 는 옛 파일의 차례대로다."""

    line: str
    sheet: Sheet
    rules: tuple[Node, ...]
    whole: bool = False


@dataclass(frozen=True)
class NewSheet:
    """새 CSS 하나. ``picks`` 는 표에 적은 차례대로다."""

    path: str
    about: str
    picks: tuple[Pick, ...]


@dataclass(frozen=True)
class StyleTable:
    """CSS 쪽 표.

    Attributes:
        left: 통째로 옮기는 파일에서 일부러 두고 온 규칙.
        old_loads: 옛 화면이 싣는 CSS 의 차례. 안 적으면 표에 나온 차례다.
        new_loads: 새 화면이 싣는 CSS 의 차례. 안 적으면 표에 적은 차례다.
        screens: 새 화면의 템플릿과 스크립트. 안 적으면 표의 새 파일에서 짐작한다.
    """

    sheets: tuple[NewSheet, ...]
    left: tuple[Pick, ...]
    old_loads: tuple[str, ...]
    new_loads: tuple[str, ...]
    screens: tuple[str, ...]

    @property
    def olds(self) -> dict[str, Sheet]:
        """표에 나온 옛 파일. 나온 차례대로다."""
        picks = [*(pick for sheet in self.sheets for pick in sheet.picks), *self.left]
        return {pick.sheet.path: pick.sheet for pick in picks}


class _Reader:
    """표 한 벌을 읽으며 틀린 것을 모은다."""

    def __init__(self, old: Tree) -> None:
        self.old = old
        self.wrong: list[str] = []
        self.sheets: dict[str, Sheet | None] = {}

    def picks(self, lines: list[str]) -> tuple[Pick, ...]:
        return tuple(pick for line in lines if (pick := self._pick(str(line).strip())))

    def _pick(self, line: str) -> Pick | None:
        found = _LINE.fullmatch(line)
        if not found:
            self.wrong.append(f"CSS 는 a.css · a.css:처음줄-끝줄 · a.css:@줄 · a.css:선택자 로 적을 것: {line}")
            return None
        sheet = self._sheet(found["path"])
        if sheet is None:
            return None
        rest = (found["rest"] or "*").strip()
        try:
            rules = tuple(chosen(sheet, rest))
        except ValueError as err:
            self.wrong.append(f"{line}: {err}")
            return None
        if not rules and rest != "*":
            self.wrong.append(f"그 자리에 규칙이 없음: {line}")
        return Pick(line, sheet, rules, rest == "*")

    def _sheet(self, path: str) -> Sheet | None:
        if path not in self.sheets:
            self.sheets[path] = None
            try:
                self.sheets[path] = Sheet(path, self.old.raw(path)) if self.old.has(path) else None
                if self.sheets[path] is None:
                    self.wrong.append(f"옛 파일이 없음: {path}")
            except Unreadable as err:
                self.wrong.append(str(err))
        return self.sheets[path]


def chosen(sheet: Sheet, rest: str) -> list[Node]:
    """``파일:`` 뒤에 적은 것이 고르는 규칙.

    Raises:
        ValueError: 줄 범위가 규칙 한가운데를 자르거나, 없는 줄이다.
    """
    rules = list(sheet.rules())
    if rest == "*":
        return rules
    if found := _RANGE.fullmatch(rest):
        return _in_range(sheet, rules, int(found[1]), int(found[2]))
    if rest.startswith("@") and rest[1:].isdigit():
        return [rule for rule in rules if sheet.line(rule.at) == int(rest[1:])]
    wanted = squeeze(rest) if rest.startswith("@") else selector(squeeze(rest))
    if exact := [rule for rule in rules if rule.head == wanted]:
        return exact
    if "*" not in wanted:
        return []
    shape = re.compile(".*".join(map(re.escape, wanted.split("*"))), re.S)
    return [rule for rule in rules if shape.fullmatch(rule.head)]


def _in_range(sheet: Sheet, rules: list[Node], first: int, last: int) -> list[Node]:
    count = sheet.text.count("\n") + (not sheet.text.endswith("\n"))
    if not 1 <= first <= last <= count:
        raise ValueError(f"옛 파일에 없는 줄 (모두 {count}줄)")
    found = []
    for rule in rules:
        start, end = sheet.lines(rule)
        if end < first or last < start:
            continue
        if start < first or last < end:
            raise ValueError(f"규칙 한가운데를 자름. {rule.head[:50]} 은 {start}-{end}줄")
        found.append(rule)
    return found


def read_styles(path: Path, old: Tree) -> StyleTable:
    """표에서 새 파일이 ``.css`` 인 줄을 읽는다.

    Raises:
        TableError: 모르는 칸이 있거나, 없는 파일 · 줄 · 선택자거나, 한 규칙을 두 번 적었다.
    """
    reader = _Reader(old)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        sheets = [NewSheet(new, part.get("about", ""), reader.picks(list(part["from"])))
                  for new, part in data["moves"].items() if new.endswith(".css")]
        left = reader.picks(list(data.get("leave", [])))
        loads = data.get("loads", {})
        old_loads, new_loads = tuple(loads.get("old", [])), tuple(loads.get("new", []))
        screens = tuple(data.get("screens", []))
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as err:
        raise TableError(f"표를 읽지 못했습니다: {err!r}") from err
    wrong = [f"모르는 칸: {name}" for name in data.keys() - KNOWN]
    wrong += [*reader.wrong, *_unknown_loads(loads, old_loads, old)]
    sheets = [_without(sheet, left) for sheet in sheets]
    if wrong := [*wrong, *_twice(sheets)]:
        raise TableError("\n".join(wrong))
    return StyleTable(tuple(sheets), left, old_loads, new_loads, screens)


def _unknown_loads(loads: dict[str, object], paths: tuple[str, ...], old: Tree) -> list[str]:
    wrong = [f"loads 에는 old 와 new 만 적을 것: {name}" for name in loads.keys() - {"old", "new"}]
    return wrong + [f"loads 의 옛 파일이 없음: {path}" for path in paths if not old.has(path)]


def _without(sheet: NewSheet, left: tuple[Pick, ...]) -> NewSheet:
    """두고 올 규칙을 뺀 것. 통째로 옮기는 파일도 하나라도 빼면 통째가 아니다."""
    gone = {rule for pick in left for rule in pick.rules}
    if not gone:
        return sheet
    picks = [Pick(pick.line, pick.sheet, tuple(rule for rule in pick.rules if rule not in gone), pick.whole and gone.isdisjoint(pick.rules))
             for pick in sheet.picks]
    return NewSheet(sheet.path, sheet.about, tuple(picks))


def _twice(sheets: list[NewSheet]) -> list[str]:
    wrong, seen = [], {}
    for sheet in sheets:
        for pick in sheet.picks:
            again = [rule for rule in pick.rules if rule in seen]
            if again:
                rule = again[0]
                more = f" 외 {len(again) - 1}개" if len(again) > 1 else ""
                wrong.append(f"두 번 적은 규칙: {pick.sheet.path}:{pick.sheet.line(rule.at)} {rule.head[:50]}{more} ({seen[rule]} · {pick.line})")
            seen.update(dict.fromkeys(pick.rules, pick.line))
    return wrong
