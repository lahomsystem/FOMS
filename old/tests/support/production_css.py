"""생산 화면 꾸밈(CSS)을 줄이 아니라 값으로 읽는 도구.

시험이 `".pp-why { bottom: 62px; }" in css` 처럼 줄을 통째로 견주면, 줄 차례를 바꾸거나 값을 하나 더하기만 해도
뜻은 그대로인데 깨진다. 여기서는 "이 고르개의 이 값"만 묻는다.

- `value(파일, 고르개, 속성)` — 조건 밖에서 정한 값. 같은 고르개가 여럿이면 나중 것, 없으면 None.
- `value(…, within="@media (max-width: 900px)")` — 바로 그 조건 안에서 정한 값. 겹친 조건은 바깥부터 ` > ` 로 잇는다.
- `rules_for(파일, 고르개)` — 조건 안팎을 가리지 않고 그 고르개로 적힌 규칙 모두.
- `mentions(파일, 클래스)` — 그 클래스가 섞인 규칙 모두("어디서도 숨기지 않는다"를 볼 때).
- `px(값)` · `scales(값)` — `calc(15px * var(--foms-fs, 1))` 은 15.0 이고, 글자 크기 손잡이를 따라간다.
- `color(파일, 고르개, 속성)` — `var(--토큰)` 을 끝까지 풀어 준다. 대비는 `color_contrast` 로 잰다.

찾은 값이 화면에서 지는 값이면(뒤에 겹치는 속성이 있다 · 다른 조건의 같은 고르개가 뒤에 온다 · `!important` 가 있다)
돌려주지 않고 까닭을 말하며 실패한다. 두 조건이 한꺼번에 맞을 수 없는 사이인지는 따지지 않는다. 더 센 고르개가
따로 있는지는 모른다.
"""
from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path
from typing import NamedTuple

CSS_DIR = Path(__file__).resolve().parents[2] / "static/css/contexts/production"
FONT_KNOB = "var(--foms-fs"
_KNOB_SIZE = re.compile(r"calc\((-?[\d.]+px) \* var\(--foms-fs, 1\)\)")
_NUMBER = re.compile(r"(?<![\w.#-])-?(?:\d+(?:\.\d+)?|\.\d+)(?:%|[a-z]+)?")
_NOT_SIZE = re.compile(r"\b(?:var|rgba?|hsla?)\([^()]*\)|#[0-9a-fA-F]+\b")  # 토큰 이름과 색에 든 숫자는 크기가 아니다
_VAR = re.compile(r"var\((--[\w-]+)(?:,\s*((?:[^()]|\((?:[^()]|\([^()]*\))*\))*))?\)")  # 대신 값 안의 괄호는 두 겹까지

_SIDES = ("top", "right", "bottom", "left")
_LINE = ("width", "style", "color")
#: 줄여 적는 속성이 한꺼번에 정하는 것들(크롬이 실제로 나누는 대로다). 여기 없는 속성은 저 하나만 정한다.
_PARTS: dict[str, tuple[str, ...]] = {
    "inset": _SIDES, "gap": ("row-gap", "column-gap"), "flex-flow": ("flex-direction", "flex-wrap"),
    "font": ("font-style", "font-variant-numeric", "font-weight", "font-stretch", "font-size", "line-height", "font-family"),
    "border": tuple(f"border-{side}-{part}" for side in _SIDES for part in _LINE),
    "border-radius": ("border-top-left-radius", "border-top-right-radius", "border-bottom-right-radius", "border-bottom-left-radius"),
    "grid-area": ("grid-row-start", "grid-row-end", "grid-column-start", "grid-column-end"),
    **{f"border-{side}": tuple(f"border-{side}-{part}" for part in _LINE) for side in _SIDES},
    **{f"border-{part}": tuple(f"border-{side}-{part}" for side in _SIDES) for part in _LINE},
    **{f"{box}-block": (f"{box}-top", f"{box}-bottom") for box in ("margin", "padding")},
    **{f"{box}-inline": (f"{box}-left", f"{box}-right") for box in ("margin", "padding")},
    **{f"place-{what}": (f"align-{what}", f"justify-{what}") for what in ("items", "content", "self")},
    **{name: tuple(f"{name}-{part}" for part in parts.split()) for name, parts in {
        "margin": "top right bottom left", "padding": "top right bottom left", "outline": "width style color",
        "background": "color image position size repeat origin clip attachment", "flex": "grow shrink basis",
        "overflow": "x y", "overscroll-behavior": "x y", "grid-row": "start end", "grid-column": "start end",
        "grid-template": "rows columns areas", "text-decoration": "line style color thickness",
        "list-style": "type position image", "container": "name type",
        "transition": "property duration timing-function delay behavior",
        "animation": "name duration timing-function delay iteration-count direction fill-mode play-state",
    }.items()},
}


class Rule(NamedTuple):
    selectors: tuple[str, ...]
    within: tuple[str, ...]  # 바깥 조건부터 차례로
    props: dict[str, str]


def _one_line(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _selector(text: str) -> str:
    return _one_line(re.sub(r"\s*([>+~])\s*", r" \1 ", text))


def _split(text: str, mark: str) -> list[str]:
    """괄호와 따옴표 안은 건너뛰고 mark 로 나눈다."""
    out, depth, quote, start = [], 0, "", 0
    for at, ch in enumerate(text):
        if quote:
            quote = "" if ch == quote else quote
        elif ch in "\"'":
            quote = ch
        elif ch in "([":
            depth += 1
        elif ch in ")]":
            depth -= 1
        elif ch == mark and not depth:
            out.append(text[start:at])
            start = at + 1
    return [part.strip() for part in (*out, text[start:]) if part.strip()]


def parse(css: str) -> tuple[Rule, ...]:
    """CSS 글을 규칙 목록으로. 움직임(@keyframes) 안의 것은 뺀다."""
    out: list[Rule] = []
    heads: list[str] = []
    text = quote = ""
    for ch in re.sub(r"/\*.*?\*/", " ", css, flags=re.S):
        if quote or ch in "\"'":
            quote = ("" if ch == quote else quote) if quote else ch
            text += ch
        elif ch == "{":
            heads.append(_one_line(text))
            text = ""
        elif ch == "}":
            head = heads.pop()
            if not head.startswith("@") and not any(h.startswith("@keyframes") for h in heads):
                props: dict[str, str] = {}
                for name, _, val in (part.partition(":") for part in _split(text, ";")):
                    props.pop(name.strip(), None)  # 같은 속성을 두 번 적으면 차례도 뒤엣것을 따른다
                    props[name.strip()] = _one_line(val)
                out.append(Rule(tuple(_selector(s) for s in _split(head, ",")), tuple(heads), props))
            text = ""
        elif ch == ";" and not heads:
            text = ""
        else:
            text += ch
    assert not heads, f"닫지 않은 괄호: {heads}"
    return tuple(out)


@lru_cache(maxsize=None)
def rules(name: str) -> tuple[Rule, ...]:
    return parse((CSS_DIR / name).read_text(encoding="utf-8"))


def rules_for(name: str, selector: str) -> list[Rule]:
    return [rule for rule in rules(name) if _selector(selector) in rule.selectors]


def mentions(name: str, cls: str) -> list[Rule]:
    word = re.compile(rf"\.{re.escape(cls.lstrip('.'))}(?![\w-])")
    return [rule for rule in rules(name) if any(word.search(s) for s in rule.selectors)]


def longhands(prop: str) -> frozenset[str]:
    """이 속성이 실제로 정하는 낱낱의 속성(``padding`` 은 네 변). 둘이 겹치면 나중에 적은 쪽이 이긴다."""
    return frozenset(_PARTS.get(prop, (prop,)))


def value(name: str, selector: str, *props: str, within: str = "") -> str | None:
    """이 고르개가 이 조건에서 정한 값. 속성을 여럿 주면(`"border-color", "border"`) 그 가운데 맨 나중에 적은 것이다."""
    asked, found, winner = frozenset().union(*map(longhands, props)), None, ""
    for rule in rules_for(name, selector):
        where = " > ".join(rule.within)
        here = where == within
        if where and not within:  # 조건을 묻지 않았으면 조건 밖의 값만 본다
            continue
        for prop, val in rule.props.items():
            if not asked & longhands(prop):
                continue
            assert "!important" not in val, f"{name} 의 {selector} 는 !important 때문에 차례로 가릴 수 없습니다: {prop}: {val}"
            if here and prop in props:
                found, winner = val, ""
            elif here or found is not None:
                winner = f"{prop}: {val}" + ("" if here else f" ({where or '조건 밖'})")
    assert not winner, f"{name} 의 {selector} 에서 {props} 는 뒤에 온 `{winner}` 에 밀립니다. 화면에 나오는 값을 물어보십시오."
    return found


def px(val: str | None) -> float:
    """이 값에 든 크기 하나. 글자 크기 손잡이를 곱한 값은 손잡이가 1일 때의 크기다. 숫자가 여럿이거나 다른 셈이 있으면 실패한다."""
    plain = _NOT_SIZE.sub(" ", _KNOB_SIZE.sub(r"\1", val or ""))
    sizes = _NUMBER.findall(plain)
    assert len(sizes) == 1 and sizes[0].endswith("px") and not re.search(r"\b(calc|min|max|clamp)\(", plain), f"크기 하나로 읽을 수 없는 값: {val!r}"
    return float(sizes[0].removesuffix("px"))


def scales(val: str | None) -> bool:
    return FONT_KNOB in (val or "")


@lru_cache(maxsize=None)
def tokens(*names: str) -> dict[str, str]:
    """파일들이 조건 밖에서 정한 `--토큰` 의 값. 다른 토큰을 가리키면 끝까지 푼다."""
    raw = {key: val for name in names for rule in rules(name) if not rule.within
           for key, val in rule.props.items() if key.startswith("--")}
    return {key: resolve(val, raw) for key, val in raw.items()}


def resolve(val: str, known: dict[str, str]) -> str:
    """``var(--토큰)`` 을 끝까지 푼다. 모르는 토큰은 대신 값을 쓰고, 대신 값도 없으면 그 글 그대로 둔다."""
    for _ in range(8):
        before, val = val, _VAR.sub(lambda ref: known.get(ref[1], ref[0] if ref[2] is None else ref[2]), val)
        if val == before:
            return val
    raise AssertionError(f"토큰이 서로를 가리킵니다: {val}")


def color(name: str, selector: str, prop: str = "color", *, within: str = "", also: tuple[str, ...] = ()) -> str:
    val = value(name, selector, prop, within=within)
    assert val is not None, f"{name} 의 {selector} 에 {prop} 이 없음"
    found = resolve(val, tokens(name, *also)).lower()
    assert "var(" not in found, f"{name} 의 {selector} {prop}: 정해지지 않은 토큰이 있음 — {found}"
    return found
