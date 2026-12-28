"""옮긴 CSS 를 일부러 틀리게 고친 사본. 견주는 도구가 잡는지 볼 때 쓴다."""
from __future__ import annotations

import random
import re
from collections.abc import Callable, Iterator

from tools.qa.css_rules import Node, Sheet

#: 고친 글과 한 일. 할 수 없으면 None.
Change = Callable[[str, list[Node], random.Random], "tuple[str, str] | None"]


def _body(text: str, rule: Node) -> list[tuple[int, int]]:
    """규칙 안의 선언 자리. 주석과 따옴표가 든 규칙은 건드리지 않는다."""
    inside = text[rule.inner:rule.end - 1]
    if not rule.inner or re.search(r"/\*|['\"{(]", inside):
        return []
    found, at = [], rule.inner
    for piece in inside.split(";"):
        if ":" in piece:
            found.append((at + len(piece) - len(piece.lstrip()), at + len(piece)))
        at += len(piece) + 1
    return found


def _line(change: Callable[[str, random.Random], str | None]) -> Change:
    """선언 하나를 바꾸는 일."""
    def run(text: str, rules: list[Node], dice: random.Random) -> tuple[str, str] | None:
        rule = dice.choice(rules)
        spots = _body(text, rule)
        if not spots:
            return None
        start, end = dice.choice(spots)
        new = change(text[start:end], dice)
        if new is None or new == text[start:end]:
            return None
        return text[:start] + new + text[end:], f"{rule.head[:50]} {{{text[start:end]}}} → {new or '빼기'}"
    return run


def _value(line: str, _: random.Random) -> str | None:
    if number := re.search(r"(?<![#\w])\d+", line.partition(":")[2]):
        at = line.index(":") + 1
        return line[:at + number.start()] + str(int(number[0]) + 1) + line[at + number.end():]
    return line + "x"


def _strong(line: str, _: random.Random) -> str:
    return line.replace("!important", "").rstrip() if "!important" in line else line + " !important"


def _other_name(line: str, _: random.Random) -> str:
    name, _, value = line.partition(":")
    return f"{name.strip()}-x:{value}"


def _pair(text: str, rules: list[Node], dice: random.Random) -> tuple[str, str] | None:
    """한 규칙 안의 이웃한 두 선언을 바꾼다."""
    rule = dice.choice(rules)
    spots = _body(text, rule)
    if len(spots) < 2:
        return None
    at = dice.randrange(len(spots) - 1)
    (a, b), (c, d) = spots[at], spots[at + 1]
    return text[:a] + text[c:d] + text[b:c] + text[a:b] + text[d:], f"{rule.head[:50]} {{{text[a:b]} ↔ {text[c:d]}}}"


def _selector(text: str, rules: list[Node], dice: random.Random) -> tuple[str, str] | None:
    rule = dice.choice(rules)
    names = list(re.finditer(r"[.#][\w-]+", text[rule.at:rule.inner - 1]))
    if not names or "/*" in text[rule.at:rule.inner]:
        return None
    end = rule.at + dice.choice(names).end()
    return text[:end] + "-x" + text[end:], f"{rule.head[:60]}"


def _fewer(text: str, rules: list[Node], dice: random.Random) -> tuple[str, str] | None:
    """쉼표로 이은 선택자에서 하나를 뺀다."""
    rule = dice.choice(rules)
    head = text[rule.at:rule.inner - 1]
    if "," not in head or re.search(r"[(@]|/\*", head):
        return None
    parts = head.split(",")
    parts.pop(dice.randrange(len(parts) - 1))
    return text[:rule.at] + ",".join(parts) + text[rule.inner - 1:], f"{rule.head[:60]}"


def _drop(text: str, rules: list[Node], dice: random.Random) -> tuple[str, str]:
    rule = dice.choice(rules)
    return text[:rule.at] + text[rule.end:], f"{rule.head[:60]}"


def _twice(text: str, rules: list[Node], dice: random.Random) -> tuple[str, str]:
    rule = dice.choice(rules)
    return text[:rule.end] + "\n.zz-new{color:red}" + text[rule.end:], f"{rule.head[:60]} 뒤에"


def _condition(text: str, rules: list[Node], dice: random.Random) -> tuple[str, str] | None:
    """바깥 @media 의 숫자를 바꾼다."""
    holders = [rule.holder for rule in rules if rule.holder and re.search(r"\d", rule.holder.head)]
    if not holders:
        return None
    holder = dice.choice(holders)
    head = text[holder.at:holder.inner]
    return text[:holder.at] + re.sub(r"\d+", lambda found: str(int(found[0]) + 1), head, count=1) + text[holder.inner:], holder.head[:60]


def _unwrap(text: str, rules: list[Node], dice: random.Random) -> tuple[str, str] | None:
    """바깥 조건을 벗긴다."""
    holders = [rule.holder for rule in rules if rule.holder and rule.holder.group and not rule.holder.holder]
    if not holders:
        return None
    holder = dice.choice(holders)
    return text[:holder.at] + text[holder.inner:holder.end - 1] + text[holder.end:], holder.head[:60]


def _wrap(text: str, rules: list[Node], dice: random.Random) -> tuple[str, str]:
    rule = dice.choice(rules)
    return text[:rule.at] + "@media print{" + text[rule.at:rule.end] + "}" + text[rule.end:], f"{rule.head[:60]}"


def _order(text: str, rules: list[Node], dice: random.Random) -> tuple[str, str] | None:
    """같은 묶음 안의 두 규칙을 바꾼다. 열 개 안쪽에서 고른다."""
    at = dice.randrange(len(rules))
    near = [rule for rule in rules[at + 1:at + 10] if rule.holder is rules[at].holder]
    if not near:
        return None
    a, b = rules[at], dice.choice(near)
    return text[:a.at] + text[b.at:b.end] + text[a.end:b.at] + text[a.at:a.end] + text[b.end:], f"{a.head[:60]} ↔ {b.head[:60]}"


CHANGES: dict[str, Change] = {
    "선언 빼기": _line(lambda line, dice: ""), "값 바꾸기": _line(_value), "!important 바꾸기": _line(_strong),
    "속성 이름 바꾸기": _line(_other_name), "선언 차례 바꾸기": _pair, "선택자 바꾸기": _selector, "선택자 하나 빼기": _fewer,
    "규칙 빼기": _drop, "규칙 더하기": _twice, "조건 바꾸기": _condition, "조건 벗기기": _unwrap, "조건 씌우기": _wrap,
    "규칙 차례 바꾸기": _order,
}


def wrong_sheets(path: str, text: str, each: int, seed: int = 7) -> Iterator[tuple[str, str, str]]:
    """(무엇을, 어디를, 고친 글). 종류마다 ``each`` 개까지."""
    dice = random.Random(f"{path}:{seed}")
    rules = [rule for rule in Sheet(path, text).rules() if not rule.head.startswith("@")]
    for kind, change in CHANGES.items():
        seen: set[str] = set()
        for _ in range(each * 12):
            if rules and len(seen) < each and (made := change(text, rules, dice)) and made[0] not in seen and made[0] != text:
                seen.add(made[0])
                yield kind, made[1], made[0]
