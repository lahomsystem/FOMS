"""규칙의 차례가 바뀌어 화면이 달라질 수 있는 짝을 찾는다.

두 규칙이 같은 요소에 닿고, 세기(선택자의 특이도와 !important)가 같고, 같은 속성에 다른 값을 줄 때만 나중 것이 이긴다.
그래서 그런 짝이 뒤집혔을 때만 알린다. 같은 요소에 닿는지는 끝까지 알 수 없으니 아닐 수 있는 것도 넉넉히 알린다.
"""
from __future__ import annotations

import re
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from functools import cache
from itertools import combinations

from tools.qa.css_rules import split_top

Weight = tuple[int, int, int]
_PART = re.compile(r"""(?P<id>\#(?:\\.|[\w-])+)|(?P<class>\.(?:\\.|[\w-])+)|(?P<attr>\[[^\]]*\])
                       |(?P<element>::[\w-]+|:(?:before|after|first-line|first-letter)\b)|(?P<pseudo>:[\w-]+)
                       |(?P<tag>(?:\\.|[\w-])+)|(?P<joint>[>~+\s]+)|(?P<open>\()|(?P<any>.)""", re.X | re.S)
_SIDES = ("top", "right", "bottom", "left")
_FAMILY = {**dict.fromkeys(_SIDES, "inset"), "line-height": "font", "gap": "gap", "row-gap": "gap", "column-gap": "gap", "grid-gap": "gap",
           "grid-row-gap": "gap", "grid-column-gap": "gap", "column-count": "columns", "column-width": "columns", "text-wrap": "white-space", "white-space": "white-space",
           "text-wrap-mode": "white-space", "width": "size", "height": "size", "inline-size": "size", "block-size": "size",
           **{f"{how}-{what}": f"place-{what}" for how in ("align", "justify", "place") for what in ("items", "content", "self")}}
#: 이름만 다른 같은 속성.
_ALIAS = {"word-wrap": "overflow-wrap", **{f"page-break-{where}": f"break-{where}" for where in ("before", "after", "inside")}}
_BOXES = ("margin", "padding", "inset", "border", "scroll-margin", "scroll-padding", "size")


@dataclass(frozen=True)
class Styled:
    """차례를 따질 규칙 하나.

    Attributes:
        name: 사람이 볼 자리.
        head: 선택자나 @keyframes 이름.
        layered: @layer 안에 있는가.
    """

    name: str
    head: str
    declarations: tuple[str, ...]
    layered: bool = False


@dataclass(frozen=True)
class Swap:
    """뒤집힌 짝. ``sure`` 는 두 선택자의 끝이 같은 이름을 나눠 쓴다는 뜻이다."""

    before: int
    after: int
    names: tuple[str, ...]
    sure: bool


def swaps(rules: Sequence[Styled], places: Sequence[int]) -> list[Swap]:
    """옛 차례대로 준 규칙과 새 차례의 자리를 견주어 뒤집힌 짝을 모은다. 확실한 것이 먼저다."""
    found: dict[tuple[int, int], bool] = {}
    for bucket in _buckets(rules).values():
        if all(places[a] < places[b] for a, b in zip(bucket, bucket[1:], strict=False)):
            continue
        for a, b in combinations(bucket, 2):
            if places[a] > places[b] and (a, b) not in found:
                found[a, b] = True
    result = [swap for a, b in sorted(found) if (swap := _swap(rules, a, b))]
    return sorted(result, key=lambda swap: not swap.sure)


def _swap(rules: Sequence[Styled], a: int, b: int) -> Swap | None:
    one, two = rules[a], rules[b]
    if one.head.startswith("@") or two.head.startswith("@"):
        return Swap(a, b, (one.head,), True) if one.head == two.head and one.declarations != two.declarations else None
    names = tuple(_clash(one, two))
    if not names:
        return None
    met = [_shares(x, y) for x in _selectors(one.head) for y in _selectors(two.head)
           if _may_meet(x, y) and (one.layered or two.layered or weight(x) == weight(y))]
    return Swap(a, b, names, any(met)) if met else None


def _buckets(rules: Sequence[Styled]) -> dict[str, list[int]]:
    """겹칠 수 있는 속성끼리 모은 규칙. ``all`` 은 모든 묶음에 넣는다."""
    found: dict[str, list[int]] = {}
    wide = []
    for at, rule in enumerate(rules):
        if rule.head.startswith("@"):
            found.setdefault(rule.head, []).append(at)
            continue
        families = {_family(name) for name, _, _ in _properties(rule.declarations)}
        if "all" in families:
            wide.append(at)
        for family in families:
            found.setdefault(family, []).append(at)
    return {family: sorted({*rows, *wide}) for family, rows in found.items()} if wide else found


@cache
def _properties(declarations: tuple[str, ...]) -> tuple[tuple[str, str, bool], ...]:
    """(속성, 값, !important 인가). 안에 규칙이 든 것은 무엇을 바꿀지 모르니 all 로 본다."""
    found: dict[tuple[str, bool], str] = {}
    for line in declarations:
        name, _, value = line.partition(":")
        if "{" in line and not name.startswith("--"):
            name, value = "all", line
        strong = value.endswith("!important")
        name = name if name.startswith("--") else re.sub(r"^-(?:webkit|moz|ms|o)-", "", name)
        found[_ALIAS.get(name, name), strong] = value
    return tuple((name, value, strong) for (name, strong), value in found.items())


def _clash(one: Styled, two: Styled) -> Iterator[str]:
    """두 규칙이 다른 값을 주는 속성."""
    for name, value, strong in _properties(one.declarations):
        for other, another, too in _properties(two.declarations):
            if strong == too and (name != other or value != another) and overlaps(name, other):
                yield name if name == other else f"{name} · {other}"


@cache
def _family(name: str) -> str:
    if name.startswith("--"):
        return name
    if name in _FAMILY:
        return _FAMILY[name]
    if name.startswith(("scroll-margin", "scroll-padding")):
        return "-".join(name.split("-")[:2])
    return re.sub(r"^(?:min|max)-(?=width|height|inline|block)", "size-", name).split("-")[0]


@cache
def overlaps(one: str, two: str) -> bool:
    """한쪽을 적으면 다른 쪽도 바뀌는 속성인가."""
    if one == two:
        return True
    if "all" in (one, two):
        return not (one.startswith("--") or two.startswith("--"))
    if one.startswith("--") or two.startswith("--") or _family(one) != _family(two):
        return False
    if any((word in one) != (word in two) for word in ("radius", "collapse", "spacing")):
        return False
    if "flex" in (one, two) and {one, two} & {"flex-direction", "flex-wrap", "flex-flow"}:
        return False
    if one.startswith(f"{two}-") or two.startswith(f"{one}-"):
        return True
    family = _family(one)
    if family in _BOXES:
        return _boxes_overlap(one, two)
    if family == "font":
        return "font" in (one, two)
    if family == "gap" or family.startswith("place-"):
        return one.split("-")[0] in ("gap", "place") or two.split("-")[0] in ("gap", "place") or "grid-gap" in (one, two) or one[-7:] == two[-7:]
    if family == "flex":
        return "flex-flow" in (one, two) and bool({one, two} & {"flex-direction", "flex-wrap"})
    if family == "grid":
        return "grid-area" in (one, two) and not any(name.startswith(("grid-template", "grid-auto")) for name in (one, two))
    return family in ("columns", "white-space")


def _boxes_overlap(one: str, two: str) -> bool:
    """네 변을 가진 속성. 변이 다르거나 보는 것(색 · 굵기)이 다르면 안 겹친다. inline · block 은 어느 변인지 모르니 겹친다고 본다."""
    if one.split("-")[0] != two.split("-")[0] and {one[:4], two[:4]} & {"min-", "max-"}:
        return False
    if {name.removeprefix("min-").removeprefix("max-") for name in (one, two)} == {"width", "height"}:
        return False
    sides = [{side for side in _SIDES if side in name.split("-")} for name in (one, two)]
    looks = [{look for look in ("color", "width", "style", "radius", "image") if look in name.split("-")} for name in (one, two)]
    logical = any(word in name.split("-") for name in (one, two) for word in ("inline", "block"))
    if "border" in (one.split("-")[0], two.split("-")[0]) and all(looks) and looks[0] != looks[1]:
        return False
    return logical or not all(sides) or (sides[0] == sides[1] if "radius" in one else bool(sides[0] & sides[1]))


@cache
def _selectors(head: str) -> tuple[str, ...]:
    return tuple(split_top(head))


@cache
def pieces(selector: str) -> tuple[tuple[str, str, str], ...]:
    """선택자를 (종류, 글, 괄호 안)으로."""
    found, at = [], 0
    while at < len(selector):
        part = _PART.match(selector, at)
        assert part and part.lastgroup
        at = part.end()
        kind, inside = part.lastgroup, ""
        if kind in ("pseudo", "element") and selector[at:at + 1] == "(":
            end = _closing(selector, at)
            inside, at = selector[at + 1:end], end + 1
        found.append((kind, part[0], inside))
    return tuple(found)


def _closing(text: str, at: int) -> int:
    depth = 0
    for spot in range(at, len(text)):
        depth += (text[spot] == "(") - (text[spot] == ")")
        if not depth:
            return spot
    return len(text)


@cache
def weight(selector: str) -> Weight:
    """선택자의 특이도 (id, class, 태그)."""
    total = [0, 0, 0]
    for kind, text, inside in pieces(selector):
        extra = (0, 0, 0)
        if kind == "pseudo" and text in (":is", ":not", ":has", ":where", ":matches"):
            extra = (0, 0, 0) if text == ":where" else max(map(weight, split_top(inside)), default=extra)
        elif kind == "id":
            extra = (1, 0, 0)
        elif kind in ("class", "attr", "pseudo"):
            extra = (0, 1, 0)
            if " of " in inside:
                more = max(map(weight, split_top(inside.partition(" of ")[2])))
                extra = (more[0], more[1] + 1, more[2])
        elif kind in ("tag", "element"):
            extra = (0, 0, 1)
        total = [a + b for a, b in zip(total, extra, strict=True)]
    return total[0], total[1], total[2]


@cache
def _last(selector: str) -> dict[str, frozenset[str]]:
    """맨 오른쪽 덩이가 가리키는 요소의 이름들."""
    found: dict[str, set[str]] = {}
    for kind, text, _ in pieces(selector):
        if kind == "joint":
            found = {}
        else:
            found.setdefault(kind, set()).add(text.lower() if kind == "tag" else text.lstrip(":") if kind == "element" else text)
    return {kind: frozenset(names) for kind, names in found.items()}


def _may_meet(one: str, two: str) -> bool:
    """한 요소에 함께 닿을 수 있는가."""
    a, b = _last(one), _last(two)
    if a.get("element") != b.get("element"):
        return False
    return not any(a.get(kind) and b.get(kind) and a[kind] != b[kind] for kind in ("id", "tag"))


def _shares(one: str, two: str) -> bool:
    a, b = _last(one), _last(two)
    return any(a.get(kind, frozenset()) & b.get(kind, frozenset()) for kind in ("id", "class", "attr", "tag"))
