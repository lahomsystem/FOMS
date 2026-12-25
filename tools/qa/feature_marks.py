"""기능 목록의 화면 줄 이름에서 표지를 뽑아, 새 화면 코드의 어느 파일에 있고 화면에 실제로 나왔는지 찾는다.

직접 돌리지 않고 `feature_match.py` 가 불러 쓴다. 표지는 `feature_seen.py` 가 적는 낱말과 꼴이 같다
(`<button>` · `class=x` · `data-x` · `data-x=값` · `글=글자`). `href^=/edit/` 는 '/edit/ 로 시작하는 href' 이다.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, NamedTuple

VALUE = r"[\w:.\-]+(?= |$)"
ELEMENT = re.compile(r"(\S+) (<[\w-]+>) ?(.*)")
DATA = re.compile(rf"(data-[\w-]+|id)(?:=({VALUE}))?")
NAMED = re.compile(r"(name|href|action|aria-label)=(.*?)(?= (?:name|href|action|aria-label)=|$)")
SELECTOR = re.compile(r"""\[([\w-]+)(?:[~^$*]?=["']?([^"'\]]*)["']?)?\]|\.([\w-]+)|#([\w-]+)""")
#: 주소에서 때마다 달라지는 자리(`${id}` · `<int:id>` · `{{ id }}` · `' + id + '`).
CHANGING = re.compile(r"\$\{[^}]*\}?|<[^>]*>|\{\{.*?\}\}|'.*")
#: 표지를 찾거나 읽기만 하는 글. 여기에만 남은 표지는 화면에 그려지지 않는다.
ONLY_READ = re.compile(r"""\[(?:data-|name|id|href|aria-)[^\]]*\]|[.#][A-Za-z_]\w*-[\w-]+"""
                       r"""|\b(?:get|has|remove)Attribute\([^)]*\)|\bcontains\([^)]*\)|\bdataset\.\w+\b(?!\s*=[^=])""")
MOST = 2


class Wanted(NamedTuple):
    """줄 하나가 뜻하는 것. `parts` 는 요소마다의 표지, `label` 은 요소에 적힌 글자."""

    parts: tuple[frozenset[str], ...] = ()
    label: str = ""

    def marks(self) -> set[str]:
        return {mark for part in self.parts for mark in part if not mark.startswith("<")}


def _element(text: str) -> tuple[set[str], str]:
    """`data-x=값 글자` · `name=q aria-label=검색 검색` · `class=a b 글자` 를 (표지, 글자)로 가른다."""
    if found := DATA.match(text):
        key, value = found.groups()
        whole = {key, f"{key}={value}"} if value and key != "id" else {f"id={value}"} if value else {key} - {"id"}
        return whole, "" if text[found.end():].startswith("=") else text[found.end():].strip()
    if text.startswith("class="):
        words = text.removeprefix("class=").split()
        count = next((i for i, word in enumerate(words) if not re.fullmatch(r"[A-Za-z_][\w-]*", word)), len(words))
        return {f"class={word}" for word in words[:count]}, " ".join(words[count:])
    marks = set()
    for key, value in NAMED.findall(text):
        fixed = CHANGING.split(value)[0].strip()
        if fixed.startswith("+ "):
            marks.add("글=" + fixed.rpartition(" + ")[2])
        elif key in ("href", "action") and fixed:
            marks.add(f"{key}^={fixed.split(' ')[0]}")
        elif key == "name" and fixed:
            marks.add(f"name={fixed.split(' ')[0]}")
        elif fixed:
            words = fixed.split()
            half = len(words) // 2
            marks.add("aria-label=" + " ".join(words[:half] if half and words[:half] == words[half:] else words))
    return marks, ""


def _selector(text: str) -> tuple[frozenset[str], ...]:
    """`[data-a] [data-b="1"], .c` 에 나오는 요소마다의 표지."""
    parts = []
    for one in re.split(r"[\s,>]+(?![^\[]*\])", text):
        marks = set()
        for key, value, of_class, of_id in SELECTOR.findall(one):
            marks |= {key, f"{key}={value}"} if key.startswith("data-") and value else {key} if key.startswith("data-") else set()
            marks |= {f"{key}={value}"} if key and value and not key.startswith("data-") else set()
            marks |= {f"class={of_class}"} if of_class else {f"id={of_id}"} if of_id else set()
        parts += [frozenset(marks)] if marks else []
    return tuple(parts)


def wanted(kind: str, name: str) -> Wanted:
    """줄의 이름이 가리키는 표지. 못 읽으면 빈 것."""
    _, _, rest = name.partition(" ")
    if kind == "화면 요소" and (found := ELEMENT.fullmatch(name)):
        marks, label = _element(found[3])
        return Wanted((frozenset({found[2], *marks}),), label) if marks else Wanted()
    if kind == "JS 누르는 자리":
        return Wanted(_selector(rest))
    if kind in ("JS 붙이는 표지", "화면이 넘기는 주소"):
        return Wanted((frozenset({rest}),))
    return Wanted()


def _word(text: str, word: str) -> bool:
    return re.search(rf"(?<![\w-]){re.escape(word)}(?![\w-])", text) is not None


def holds(text: str, mark: str) -> bool:
    """화면 코드 글에 그 표지가 있는가. `data-a-b` 는 `dataset.aB` 로 적은 것도 찾는다."""
    key, _, value = mark.partition("=")
    if value:
        if key in ("id", "name"):
            return re.search(rf"(?<![\w-]){key}\W{{1,6}}{re.escape(value)}(?![\w-])", text) is not None
        return value in text if key.endswith("^") else _word(text, value)
    camel = re.sub(r"-(\w)", lambda m: m[1].upper(), key.removeprefix("data-"))
    return _word(text, key) or (key.startswith("data-") and re.search(rf"dataset\.{camel}\b", text) is not None)


def draws(text: str, mark: str) -> bool:
    """그 표지를 단 요소를 그리는 글이 있는가. 셀렉터에만 적힌 것은 치지 않는다."""
    return holds(ONLY_READ.sub(" ", text), mark)


def looks_for(text: str, mark: str) -> bool:
    """그 표지를 단 요소를 찾는 글(셀렉터)이 있는가."""
    return holds(" ".join(found[0] for found in ONLY_READ.finditer(text)), mark)


def has_mark(row_kind: str, path: str, text: str, mark: str) -> bool:
    """누르는 자리는 그 요소를 찾는 스크립트에, 나머지 표지는 그리는 자리에 있어야 한다."""
    return path.endswith(".ts") and looks_for(text, mark) if row_kind == "JS 누르는 자리" else draws(text, mark)


def listens(text: str, event: str) -> bool:
    return re.search(rf"""["']{re.escape(event)}["']""", text) is not None


def address(text: str, listed: str) -> bool:
    """그 주소를 만드는 글이 있는가. 통째로 없으면 마지막 조각이 따옴표 안에 있는지 본다."""
    fixed = [part for part in CHANGING.split(listed) if part.strip("/?")]
    if not fixed:
        return False
    last = re.escape(fixed[-1].strip("/").split("?")[0].rpartition("/")[2])
    return all(part in text for part in fixed) or (len(fixed) > 1 and re.search(rf"""["'`/]{last}["'`?]""", text) is not None)


def places(texts: dict[str, str], row_kind: str, name: str) -> list[str]:
    """그 줄이 있는 파일. 글자까지 있는 파일과 이름이 옛 파일과 닮은 파일이 먼저다."""
    old, _, rest = name.partition(" ")
    want = wanted(row_kind, name)
    if row_kind == "JS 듣는 움직임":
        found = [path for path, text in texts.items() if path.endswith(".ts") and listens(text, rest)]
    elif row_kind == "JS 부르는 주소":
        found = [path for path, text in texts.items() if address(text, rest)]
    else:
        marks = want.marks()
        found = [path for path, text in texts.items() if marks and all(has_mark(row_kind, path, text, mark) for mark in marks)]
    alike = set(re.split(r"[\W_]+", Path(old).stem)) - {"body", "dashboard"}
    return sorted(found, key=lambda path: (want.label not in texts[path], -len(alike & set(re.split(r"[\W_]+", path))), path))


@dataclass
class Sight:
    """`feature_seen.py` 가 남긴 갈래 하나."""

    label: str
    elements: list[frozenset[str]] = field(default_factory=list)
    listens: set[tuple[str, ...]] = field(default_factory=set)
    calls: list[str] = field(default_factory=list)
    lines: dict[str, set[int]] = field(default_factory=dict)

    @classmethod
    def read(cls, path: Path) -> Sight:
        raw: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
        return cls(raw["label"], [frozenset(one) for one in raw["elements"]], {tuple(one) for one in raw["listens"]},
                   raw["calls"], {name: set(lines) for name, lines in raw["lines"].items()})

    def showed(self, part: frozenset[str]) -> bool:
        starts = tuple(mark.replace("^=", "=") for mark in part if "^=" in mark)
        exact = {mark for mark in part if "^=" not in mark}
        return any(exact <= one and all(any(word.startswith(s) for word in one) for s in starts) for one in self.elements)

    def has(self, name: str) -> bool:
        """그 이름의 속성 · class · id 를 단 요소가 나왔는가."""
        return any(word == name or word.partition("=")[2] == name for one in self.elements for word in one)

    def called(self, listed: str) -> bool:
        """`GET /api/x/<int:id>` 를 불렀는가. 방법 없이 적은 주소는 그리로 가는 링크가 나와도 된다."""
        methods, _, path = listed.rpartition(" ")
        fixed = r"[^/?]+".join(re.escape(part) for part in CHANGING.split(path.split("?")[0]))
        whole = re.compile(rf"(?:{methods.replace('/', '|') or '[A-Z]+'}) {fixed}" + (r"(?:\?|$)" if methods else ""))
        links = [] if methods else ["GET " + word[5:] for one in self.elements for word in one if word.startswith("href=")]
        return any(whole.match(call) for call in [*self.calls, *links])


def proofs(sights: Iterable[Sight], kind: str, name: str) -> list[str]:
    """그 줄이 실제로 나온 갈래의 이름."""
    rest = name if kind == "주소" else name.partition(" ")[2]
    want = wanted(kind, name)
    if kind in ("주소", "JS 부르는 주소"):
        found = [one.label for one in sights if one.called(rest)]
    elif kind == "JS 듣는 움직임":
        found = [one.label for one in sights if any(event == rest for _, event in one.listens)]
    else:
        found = [one.label for one in sights if want.parts and all(one.showed(part) for part in want.parts)]
    first = "누르기" if kind in ("JS 누르는 자리", "JS 듣는 움직임", "JS 부르는 주소") else "답" if kind == "주소" else "화면"
    return sorted(dict.fromkeys(found), key=lambda label: not label.startswith(first))
