"""옮길 표에서 템플릿 줄만 읽는다. 옮기는 도구와 견주는 도구가 함께 쓴다. 쓰는 법은 move_template.py 맨 위에 있다."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

from tools.qa.code_tree import Tree
from tools.qa.move_table import KNOWN, TableError

HOME = "templates/"
_LINE = re.compile(r"(?P<path>[^:]+?)(?::(?:\*|(?P<first>\d+)-(?P<last>\d+)))?")


@dataclass(frozen=True)
class Cut:
    """새 템플릿 하나와 그것이 온 자리.

    Attributes:
        first: 옛 파일의 첫 줄(1부터). 파일 통째면 0.
        last: 옛 파일의 끝 줄. 그 줄까지 옮긴다.
    """

    new: str
    old: str
    first: int = 0
    last: int = 0
    about: str = ""

    @property
    def whole(self) -> bool:
        return not self.first

    @property
    def place(self) -> str:
        return self.old if self.whole else f"{self.old}:{self.first}-{self.last}"

    def holds(self, other: Cut) -> bool:
        """``other`` 가 이 자리 안에 드는가. 자기 자신은 아니다."""
        if self is other or self.old != other.old or other.whole:
            return False
        return self.whole or (self.first <= other.first and other.last <= self.last)


@dataclass(frozen=True)
class TemplateTable:
    """템플릿 쪽 표.

    Attributes:
        cuts: 표에 적은 차례대로다.
        names: include · extends · import 에 적는 이름을 바꿀 것(옛 → 새). ``templates/`` 는 뗀 이름이다.
        assets: 싣는 CSS · 스크립트의 길을 바꿀 것(옛 → 새). 새 길이 빈 글이면 싣는 줄을 뺀다.
    """

    cuts: tuple[Cut, ...]
    names: dict[str, str]
    assets: dict[str, str]

    def inside(self, holder: Cut) -> list[Cut]:
        """``holder`` 바로 안에 드는 자리. 더 안쪽 것은 빼고, 옛 파일의 차례대로 준다."""
        held = [cut for cut in self.cuts if holder.holds(cut)]
        return sorted((cut for cut in held if not any(other.holds(cut) for other in held)), key=lambda cut: cut.first)

    def loose(self) -> dict[str, list[Cut]]:
        """둘레를 옮기지 않고 떼기만 하는 자리. 옛 파일마다 모은다."""
        found: dict[str, list[Cut]] = {}
        for cut in self.cuts:
            if not cut.whole and not any(other.holds(cut) for other in self.cuts):
                found.setdefault(cut.old, []).append(cut)
        return {old: sorted(cuts, key=lambda cut: cut.first) for old, cuts in found.items()}


def lines_of(text: str) -> list[str]:
    """줄 끝을 그대로 둔 줄. 줄 끝은 \\n 만 본다."""
    return re.findall(r"[^\n]*\n|[^\n]+", text)


def read_templates(path: Path, old: Tree) -> TemplateTable:
    """표에서 새 파일이 ``.html`` 인 줄을 읽는다.

    Raises:
        TableError: 모르는 칸이 있거나, 없는 파일 · 줄이거나, 자리가 겹친다.
    """
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        rows = [(new, part.get("about", ""), list(part["from"])) for new, part in data["moves"].items() if new.endswith(".html")]
        calling = {str(a): str(b) for a, b in data.get("keep_calling", {}).items() if str(a).endswith(".html")}
        assets = {str(a): str(b) for a, b in data.get("assets", {}).items()}
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as err:
        raise TableError(f"표를 읽지 못했습니다: {err!r}") from err
    wrong = [f"모르는 칸: {name}" for name in data.keys() - KNOWN]
    cuts = [cut for new, about, lines in rows if (cut := _cut(new, about, lines, old, wrong))]
    wrong += _crossed(cuts)
    wrong += [f"keep_calling 의 템플릿은 templates/ 부터 적을 것: {a} → {b}" for a, b in calling.items()
              if not (a.startswith(HOME) and b.startswith(HOME))]
    if wrong:
        raise TableError("\n".join(wrong))
    names = {**calling, **{cut.old: cut.new for cut in cuts if cut.whole}}
    return TemplateTable(tuple(cuts), {a.removeprefix(HOME): b.removeprefix(HOME) for a, b in names.items()}, assets)


def _cut(new: str, about: str, lines: list[str], old: Tree, wrong: list[str]) -> Cut | None:
    """새 템플릿 한 줄. 틀렸으면 ``wrong`` 에 적고 None."""
    if len(lines) != 1:
        wrong.append(f"새 템플릿 하나에는 옛 자리 하나만 적을 것: {new} ({len(lines)}개)")
        return None
    found = _LINE.fullmatch(lines[0].strip())
    if not found or not found["path"].endswith(".html") or not found["path"].startswith(HOME) or not new.startswith(HOME):
        wrong.append(f"템플릿은 templates/x.html 이나 templates/x.html:처음줄-끝줄 로 적을 것: {new} ← {lines[0]}")
        return None
    path = found["path"]
    if not old.has(path):
        wrong.append(f"옛 파일이 없음: {path}")
        return None
    if not found["first"]:
        return Cut(new, path, about=about)
    first, last, count = int(found["first"]), int(found["last"]), len(lines_of(old.raw(path)))
    if not 1 <= first <= last <= count:
        wrong.append(f"옛 파일에 없는 줄: {lines[0]} (모두 {count}줄)")
        return None
    return Cut(new, path, first, last, about)


def _crossed(cuts: list[Cut]) -> list[str]:
    """두 번 적었거나 서로 걸치는 자리."""
    wrong = []
    for at, one in enumerate(cuts):
        for other in cuts[at + 1:]:
            if one.old != other.old or (not one.whole and not other.whole and (one.last < other.first or other.last < one.first)):
                continue
            if one.place == other.place:
                wrong.append(f"두 번 적은 자리: {one.place}")
            elif not one.holds(other) and not other.holds(one):
                wrong.append(f"서로 걸치는 자리: {one.place} · {other.place}")
    return wrong
