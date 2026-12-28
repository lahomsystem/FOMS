"""화면이 쓰는 class · id · data 이름을 모아, 필요한 규칙과 아무도 안 쓰는 규칙을 가린다.

새 화면은 속성과 따옴표 안의 글만 보고, 다른 화면은 파일에 든 낱말을 모두 이름으로 친다. 이름을 이어 붙여 만드는 곳
(``is-{{ x }}`` · `` `is-${x}` `` · ``'is-' + x``)은 앞뒤 글자만 맞으면 쓰는 것으로 본다.
"""
from __future__ import annotations

import re
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from pathlib import Path

from tools.qa.code_tree import Tree
from tools.qa.css_order import pieces
from tools.qa.css_rules import Node, Sheet, split_top
from tools.qa.css_table import StyleTable

GAP = "\0"
#: 다른 화면을 찾는 곳. 서버가 만드는 HTML 도 있어 파이썬도 본다.
EVERYWHERE = ("templates/**/*.html", "static/js/**/*.js", "frontend/**/*.ts", "foms/**/*.py")
_WORD = re.compile(r"[\w-]+")
_NAME = re.compile(rf"[\w{GAP}-]+")
_ATTRIBUTE = re.compile(r"""\b(?:class|id)\s*=\s*(?:"([^"]*)"|'([^']*)')""", re.I)
_TEXT = re.compile(r""""((?:\\.|[^"\\\n])*)"|'((?:\\.|[^'\\\n])*)'|`((?:\\.|[^`\\])*)`""")
_JINJA = re.compile(r"\{\{(.*?)\}\}|\{%(.*?)%\}", re.S)
_SCRIPT = re.compile(r"<script\b[^>]*>(.*?)</script>", re.S | re.I)
_CALLS = re.compile(r"""\{%[-+]?\s*(?:include|import|from)\s+(['"])(?P<name>[^'"]+)\1""")
_DATASET = re.compile(r"\bdataset(?:\.|\?\.)(\w+)|\bdataset\[\s*['\"](\w+)")
#: 뒤에 값을 이어 붙이는 앞말. ``'erp-toast-' + x`` · ``tl-s-{k}`` · ``is-${x}``.
_HEAD = re.compile(r"""([A-Za-z][\w-]+[-_](?=['"`])|[A-Za-z]\w*-[\w-]*(?=\$?\{))""")
_ANY_OF = (":is", ":where", ":has", ":matches")


@dataclass
class Names:
    """화면이 쓰는 이름. ``shapes`` 는 이어 붙여 만드는 이름의 꼴이다."""

    words: set[str] = field(default_factory=set)
    shapes: set[str] = field(default_factory=set)

    def add(self, text: str) -> None:
        """``GAP`` 이 든 글에서 이름을 모은다."""
        for name in _NAME.findall(text):
            if GAP in name:
                self.words.update(_WORD.findall(name))
                if len(name.replace(GAP, "")) > 1:
                    self.shapes.add(name)
            else:
                self.words.add(name)

    def has(self, name: str) -> bool:
        return name in self.words or self.guessed(name)

    def guessed(self, name: str) -> bool:
        """이어 붙인 이름의 꼴에만 맞는가."""
        return name not in self.words and any(re.fullmatch(".+".join(map(re.escape, shape.split(GAP))), name) for shape in self.shapes)


def template_names(text: str, names: Names) -> None:
    """템플릿 글에서. Jinja 값이 든 자리는 GAP 으로 바꾼다."""
    text = re.sub(r"\{#.*?#\}|<!--.*?-->", " ", text, flags=re.S)
    for found in _JINJA.finditer(text):
        for quoted in _TEXT.finditer(found[0]):
            names.add(_joined(quoted))
    for script in _SCRIPT.finditer(text):
        script_names(script[1], names)
    plain = _JINJA.sub(_gap, text)
    for value in _ATTRIBUTE.finditer(plain):
        names.add(value[1] or value[2] or "")
    names.words.update(re.findall(r"\bdata-[\w-]+", plain))
    names.words.update(_WORD.findall(" ".join(re.findall(r"""\bdata-[\w-]+\s*=\s*["']([^"']*)""", plain))))


def _gap(found: re.Match[str]) -> str:
    """앞말과 이어지는 값이면 GAP, 띄어 쓰는 값이면 빈칸."""
    if found[2] is not None:
        return " " if re.search(r"\s", found.string[found.end():found.end() + 1]) else GAP
    return " " if re.search(r"""['"]\s""", found[1]) else GAP


def script_names(text: str, names: Names) -> None:
    """스크립트 글에서. 따옴표 안의 낱말과 붙임표가 든 낱말, dataset 이름을 모은다."""
    text = re.sub(r"/\*.*?\*/|(?<![:'\"`\\])//[^\n]*", " ", text, flags=re.S)
    for quoted in _TEXT.finditer(text):
        names.add(_joined(quoted))
    names.words.update(word for word in _WORD.findall(text) if "-" in word)
    for found in _DATASET.finditer(text):
        names.words.add("data-" + re.sub(r"[A-Z]", lambda big: f"-{big[0].lower()}", found[1] or found[2]))


def _joined(quoted: re.Match[str]) -> str:
    """따옴표 안의 글. ``-`` 로 끝나거나 시작하면 뒤나 앞에 이어 붙이는 것으로 본다."""
    text = next(part for part in quoted.groups() if part is not None)
    if quoted[3] is not None:
        text = re.sub(r"\$\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}", GAP, text)
    head = GAP if re.match(r"[-_]\w", text) and not text.startswith("--") else ""
    return head + text + (GAP if re.search(r"\w[-_]+$", text) else "")


def used(selector: str, names: Names) -> bool:
    """선택자에 든 이름을 화면이 모두 쓰는가. ``:not()`` 안은 보지 않는다."""
    for kind, text, inside in pieces(selector):
        if kind in ("class", "id") and not names.has(text[1:].replace("\\", "")):
            return False
        if kind == "attr" and (found := re.match(r"\[\s*(data-[\w-]+)", text)) and not names.has(found[1]):
            return False
        if kind == "pseudo" and text in _ANY_OF and not any(used(each, names) for each in split_top(inside)):
            return False
    return True


def rule_names(rule: Node) -> set[str]:
    """규칙의 선택자에 든 class · id · data 이름."""
    found: set[str] = set()
    waiting = [] if rule.head.startswith("@") else [rule.head]
    while waiting:
        for kind, text, inside in pieces(waiting.pop()):
            if kind in ("class", "id"):
                found.add(text[1:].replace("\\", ""))
            elif kind == "attr" and (data := re.match(r"\[\s*(data-[\w-]+)", text)):
                found.add(data[1])
            elif inside and text != ":not":
                waiting.append(inside)
    return found


def screen_files(table: StyleTable, tree: Tree, moved: Iterable[str]) -> list[str]:
    """새 화면의 템플릿과 스크립트, 그리고 그 템플릿이 부르는 공용 조각. 틀(extends)은 넣지 않는다."""
    areas = {sheet.path.split("/")[1] for sheet in table.sheets if sheet.path.startswith("frontend/")}
    shapes = table.screens or (*(f"frontend/{area}/**/*.ts" for area in sorted(areas)), *(f"templates/{area}/**/*.html" for area in sorted(areas)))
    found = [path.relative_to(tree.root).as_posix() for shape in shapes for path in sorted(tree.root.glob(shape)) if path.is_file()]
    if not table.screens:
        found += [path for path in moved if path.endswith((".html", ".ts", ".js", ".mjs")) and tree.has(path)]
    for path in found:
        if path.endswith(".html"):
            called = (f"templates/{call['name']}" for call in _CALLS.finditer(tree.raw(path)))
            found += [name for name in dict.fromkeys(called) if name not in found and tree.has(name)]
    return list(dict.fromkeys(found))


def read_names(tree: Tree, paths: Iterable[str]) -> Names:
    names = Names()
    for path in paths:
        (template_names if path.endswith(".html") else script_names)(tree.raw(path), names)
    return names


def others_using(root: Path, wanted: set[str], skip: set[str]) -> dict[str, list[str]]:
    """이름마다 그 낱말이 들었거나 그 앞말에 값을 이어 붙이는 다른 화면의 파일."""
    found: dict[str, list[str]] = {}
    for shape in EVERYWHERE:
        for path in sorted(root.glob(shape)):
            name = path.relative_to(root).as_posix()
            if name not in skip:
                text = path.read_text(encoding="utf-8", errors="replace")
                words = {*_WORD.findall(text), *(f"data-{re.sub('[A-Z]', lambda big: '-' + big[0].lower(), a or b)}" for a, b in _DATASET.findall(text))}
                heads = tuple(set(_HEAD.findall(text)))
                for word in {*(words & wanted), *(word for word in wanted if word.startswith(heads))}:
                    found.setdefault(word, []).append(name)
    return found


@dataclass
class Sorted:
    """쓰임새로 가른 옛 규칙. 글마다 ``파일:@줄 선택자`` 꼴이라 표에 그대로 옮겨 적을 수 있다."""

    missing: list[str] = field(default_factory=list)
    elsewhere: list[str] = field(default_factory=list)
    nobody: list[str] = field(default_factory=list)
    guessed: list[str] = field(default_factory=list)


def sort_rules(sheets: Iterable[Sheet], moved: set[Node], names: Names, others: dict[str, list[str]]) -> Sorted:
    """옛 규칙을 가른다. 이름이 없는 규칙(태그만 쓴 것 · @font-face 등)은 가리지 않는다."""
    result = Sorted()
    sheets = list(sheets)
    lives = {word for sheet in sheets for rule in sheet.rules() if _wanted(rule, names) for word in _animations(sheet, rule)}
    away = Names(set(others))
    others = {**others, **_moving_elsewhere(sheets, away, others)}
    for sheet in sheets:
        for rule in sheet.rules():
            place = f"{sheet.path}:@{sheet.line(rule.at)} {rule.head[:80]}"
            frames = rule.head.split(" ")[1] if rule.head.lower().startswith("@keyframes ") else ""
            if not frames and not rule_names(rule):
                continue
            need = frames in lives or names.has(frames) if frames else _wanted(rule, names)
            if need and rule not in moved:
                result.missing.append(place)
            elif need and not frames and all(any(map(names.guessed, _own_names(one))) for one in split_top(rule.head) if used(one, names)):
                result.guessed.append(place)
            elif not need and rule in moved:
                known = {frames} if frames else rule_names(rule) if _wanted(rule, away) else set()
                files = sorted({others[word][0] for word in known if word in others})
                (result.elsewhere if files else result.nobody).append(place + (f"  ← {', '.join(files[:2])}" if files else ""))
    return result


def _moving_elsewhere(sheets: Iterable[Sheet], away: Names, others: dict[str, list[str]]) -> dict[str, list[str]]:
    """다른 화면이 쓰는 규칙이 부르는 움직임(@keyframes) 이름과 그 화면."""
    found: dict[str, list[str]] = {}
    for sheet in sheets:
        for rule in sheet.rules():
            files = [others[word][0] for word in rule_names(rule) if word in others] if _wanted(rule, away) else []
            for word in _animations(sheet, rule) if files else ():
                found.setdefault(word, files)
    return found


def _own_names(selector: str) -> Iterator[str]:
    for kind, text, _ in pieces(selector):
        if kind in ("class", "id"):
            yield text[1:]


def _wanted(rule: Node, names: Names) -> bool:
    return not rule.head.startswith("@") and any(used(each, names) for each in split_top(rule.head))


def _animations(sheet: Sheet, rule: Node) -> set[str]:
    return {word for line in sheet.declarations(rule) if re.match(r"(?:-webkit-)?animation(?:-name)?:|--", line) for word in _WORD.findall(line)}
