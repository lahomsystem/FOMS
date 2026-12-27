"""옛 템플릿에 넣은 갈림 줄이 새 템플릿에도 있는지 본다.

    python -X utf8 tools/qa/split_lines.py

한 구역이 옛 템플릿에 `{% if area_is_new('구역') %}새 파일{% else %}옛 파일{% endif %}` 을 넣으면, 같은 옛 파일을 싣는
다른 구역의 새 템플릿에도 같은 줄이 있어야 한다. 빠지면 두 구역을 함께 켠 화면에서 옛 파일이 돈다.

옛 쪽에 있어도 갈아 끼운 것이 아닌 파일은 보지 않는다. 그 구역의 새 템플릿도 싣는 공용 부품, 제 안에서 스스로 갈라지는 조각이 그렇다.
"""
from __future__ import annotations

import sys
from collections.abc import Iterator
from pathlib import Path
from typing import NamedTuple

from jinja2 import Environment

ROOT = Path(__file__).resolve().parents[2]
LOADS = {"include", "import", "from", "extends"}


class Load(NamedTuple):
    """템플릿 한 줄이 싣는 파일. old_for 는 이 줄을 옛 쪽에 둔 갈림 줄의 구역들이다."""
    name: str
    line: int
    old_for: frozenset[str]


class Missing(NamedTuple):
    """갈림 줄 없이 옛 파일을 싣는 새 템플릿의 자리와, 본보기가 될 옛 템플릿의 자리."""
    template: str
    line: int
    name: str
    area: str
    example: str


class _Fork(NamedTuple):
    """지금 읽는 자리를 감싼 조건 하나. old_first 는 `not area_is_new(…)` 라서 앞쪽이 옛것이라는 뜻이다."""
    area: str | None
    old_first: bool
    second: bool


def _tags(source: str) -> Iterator[tuple[int, list[tuple[str, str]]]]:
    """`{% … %}` 와 `{{ … }}` 하나마다 (줄 번호, 안에 든 낱말들)을 낸다."""
    words: list[tuple[str, str]] = []
    for line, kind, value in Environment(autoescape=True).lex(source):
        if kind in ("block_begin", "variable_begin"):
            words = [(kind, "")]
        elif kind in ("block_end", "variable_end"):
            yield line, words
        elif kind != "whitespace":
            words.append((kind, value.strip("'\"") if kind == "string" else value))


def _argument(words: list[tuple[str, str]], call: str) -> str | None:
    """`call('글자')` 꼴로 부른 자리의 글자."""
    for at, word in enumerate(words[:-2]):
        if word == ("name", call) and words[at + 2][0] == "string":
            return words[at + 2][1]
    return None


def _loaded(words: list[tuple[str, str]]) -> str | None:
    """이 태그가 싣는 정적 파일이나 다른 템플릿의 이름."""
    if words[0][0] == "block_begin" and words[1][1] in LOADS:
        return next((value for kind, value in words if kind == "string"), None)
    return _argument(words, "asset_url")


def _after_else(words: list[tuple[str, str]]) -> str:
    """`'새 파일' if area_is_new('구역') else '옛 파일'` 꼴로 한 태그 안에서 갈라진 옛 파일."""
    return next(value for kind, value in words[words.index(("name", "else")):] if kind == "string")


def loads(source: str) -> Iterator[Load]:
    """템플릿이 싣는 파일마다, 어느 구역의 갈림 줄에서 옛 쪽에 있는지 함께 낸다."""
    around: list[_Fork] = []
    for line, words in _tags(source):
        tag = words[1][1] if words[0][0] == "block_begin" else ""
        if tag in ("if", "for"):
            around.append(_Fork(_argument(words, "area_is_new"), ("name", "not") in words, False))
        elif tag in ("else", "elif") and around:
            around[-1] = around[-1]._replace(second=True)
        elif tag in ("endif", "endfor") and around:
            around.pop()
        elif name := _loaded(words):
            old_for = {fork.area for fork in around if fork.area and fork.second != fork.old_first}
            yield Load(name, line, frozenset(old_for))
            if inline := _argument(words, "area_is_new"):
                yield Load(_after_else(words), line, frozenset(old_for | {inline}))


class _Template(NamedTuple):
    """템플릿 하나. area 는 새 템플릿이면 그 구역, 옛 템플릿이면 빈 글자다."""
    path: str
    area: str
    loads: list[Load]
    forks: frozenset[str]


def _templates(root: Path) -> list[_Template]:
    """저장소의 템플릿을 모두 읽는다."""
    areas = {folder.name for folder in (root / "foms/areas").iterdir() if folder.is_dir()}
    found = []
    for path in sorted((root / "templates").rglob("*.html")):
        parts = path.relative_to(root / "templates").parts
        source = path.read_text(encoding="utf-8")
        forks = frozenset(area for _, words in _tags(source) if (area := _argument(words, "area_is_new")))
        found.append(_Template("/".join(parts), parts[0] if parts[0] in areas else "", list(loads(source)), forks))
    return found


def _replaced(templates: list[_Template]) -> dict[tuple[str, str], str]:
    """구역이 갈아 끼운 (옛 파일, 구역)마다, 본보기로 볼 옛 템플릿의 자리."""
    kept = {(load.name, template.area) for template in templates for load in template.loads}
    splits = {(template.path, area) for template in templates for area in template.forks}
    found: dict[tuple[str, str], str] = {}
    for template in templates:
        for load in [] if template.area else template.loads:
            for area in load.old_for:
                if (load.name, area) not in kept and (load.name, area) not in splits:
                    found.setdefault((load.name, area), f"templates/{template.path}:{load.line}")
    return found


def missing(root: Path = ROOT) -> list[Missing]:
    """새 템플릿이 갈림 줄 없이 싣는 옛 파일들."""
    templates = _templates(root)
    replaced = _replaced(templates)
    return [Missing(f"templates/{template.path}", load.line, load.name, area, example)
            for template in templates if template.area
            for load in template.loads
            for (name, area), example in replaced.items()
            if name == load.name and area not in load.old_for]


def report(found: list[Missing]) -> str:
    """고칠 자리마다 무엇을 어디에서 옮길지 적는다."""
    return "\n".join(
        f"{spot.template}:{spot.line} 이 옛 파일 {spot.name} 을 갈림 줄 없이 싣습니다.\n"
        f"    {spot.example} 에 있는 {spot.area} 갈림 줄을 이 자리에도 그대로 넣으십시오."
        for spot in found)


if __name__ == "__main__":
    spots = missing()
    print(report(spots) or "새 템플릿마다 갈림 줄이 다 있습니다.")
    sys.exit(bool(spots))
