"""옛 CSS 에 있는 규칙이 새 CSS 에도 있는지 본다. 없는 규칙은 장부에 적힌 것만 일부러 뺀 것으로 친다.

표에 적은 줄 번호는 보지 않고 옛 파일의 규칙을 모두 본다. 옛 파일에 규칙이 더해지면 표의 줄 번호가 밀려서, 새 규칙이 표에서 빠지기 때문이다.
"""
from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass

from tools.qa.code_tree import Tree
from tools.qa.css_judge import Rule, StyleJudge
from tools.qa.css_rules import Sheet, Unreadable
from tools.qa.css_table import NewSheet, Pick, StyleTable
from tools.qa.in_step_now import TableFile
from tools.qa.in_step_prints import text_print

CSS = ".css"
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


def missing_rules(tree: Tree, tables: list[TableFile]) -> list[Missing]:
    """구역의 표가 옮긴 옛 CSS 마다 새 CSS 에 없는 규칙. 아직 만들지 않은 새 파일로 마저 옮길 옛 파일은 넘어간다.

    Raises:
        Unreadable: CSS 를 읽지 못했다.
    """
    waiting = {line.partition(":")[0] for table in tables for new, lines in table.waiting.items() if new.endswith(CSS) for line in lines}
    news: dict[str, dict[str, None]] = {}
    for table in tables:
        for new, lines in table.moves.items():
            for line in lines if new.endswith(CSS) else ():
                news.setdefault(line.partition(":")[0], {})[new] = None
    olds = [old for old in news if old not in waiting and tree.has(old)]
    if not olds:
        return []
    judge = _judge(tree, olds, [*dict.fromkeys(new for old in olds for new in news[old])])
    there = {rule.key for rule in judge.new.rules}
    return [Missing(old, [*news[old]], [rule for rule in judge.old.rules if rule.path == old and rule.key not in there]) for old in olds]


def _judge(tree: Tree, olds: list[str], news: list[str]) -> StyleJudge:
    picks = tuple(Pick(old, Sheet(old, tree.raw(old)), ()) for old in olds)
    judge = StyleJudge(StyleTable(tuple(NewSheet(new, "", picks) for new in news), (), (), (), ()), tree, tree)
    if broken := {**judge.old.broken, **judge.new.broken}:
        raise Unreadable("\n".join(f"{path}: {why}" for path, why in broken.items()))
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
