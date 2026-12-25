"""옛 템플릿을 글자 그대로 새 구역 폴더로 옮긴다. 파일 통째로도, 줄 범위만 떼어서도 옮긴다.

    python -X utf8 tools/qa/move_template.py <옮길 표.json>              # 무엇을 만들지, 무엇이 막혔는지만 본다(--show 로 만들 글까지)
    python -X utf8 tools/qa/move_template.py <옮길 표.json> --write      # 만든다. 이미 있는 파일은 덮지 않는다(덮으려면 --force)

표(파이썬 · 스크립트와 같은 표에 함께 적어도 된다):
    {"moves": {"templates/board/page.html":  {"about": "현황판 화면.", "from": ["templates/orders/board.html"]},          # 파일 통째
               "templates/board/_rows.html": {"about": "주문 줄.", "from": ["templates/orders/board.html:120-180"]}},   # 120~180번째 줄
     "keep_calling": {"templates/partials/pager.html": "templates/shared/pager.html"},   # 다른 표에서 옮긴 템플릿의 이름을 바꾼다
     "assets": {"css/board.css": "dist/board.css", "css/board-more.css": "dist/board.css",   # 싣는 길을 바꾼다. 여럿이 한 묶음이면 첫 줄만 남긴다
                "js/old.js": ""}}                                                          # 빈 글이면 싣는 줄을 뺀다

줄 범위를 적으면 그 자리에 include 한 줄이 들어간다. 범위 안에 또 범위를 적어도 된다. 새 템플릿 하나에는 옛 자리 하나만 적는다.
통째로 옮기는 템플릿의 이름은 include · extends · import 에서 저절로 바뀐다. 만들기 전에 옛 화면과 견주어, 떼면 뜻이 달라지는 범위는
까닭을 말하고 아무것도 만들지 않는다. 다 옮긴 뒤에는 same_template.py 로 같은지 본다.
종료 코드: 0 옮길 수 있음(또는 옮김) · 1 표가 틀렸거나 풀 것이 남아 만들지 않음.
"""
from __future__ import annotations

import argparse
import re
import sys
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from tools.qa.code_tree import Tree  # noqa: E402
from tools.qa.move_table import TableError  # noqa: E402
from tools.qa.template_judge import CLOSES, DIFFERENT, OPENS, SAME, Judge, loads_twice, with_includes  # noqa: E402
from tools.qa.template_table import HOME, Cut, TemplateTable, lines_of, read_templates  # noqa: E402
from tools.qa.template_tree import ENV, Broken  # noqa: E402

LONGEST_FILE = 300
_ASSET = re.compile(r"""\{\{[^{}]*?\b(?:asset_url\(\s*|url_for\(\s*['"]static['"]\s*,\s*filename\s*=\s*)(['"])(?P<path>[^'"]+)\1[^{}]*\}\}""")
_ANY_ASSET = re.compile(r"""\b(?:asset_url\(\s*|url_for\(\s*['"]static['"]\s*,\s*filename\s*=\s*)(['"])(?P<path>[^'"]+)\1""")
_CALL = re.compile(r"\{%[-+]?\s*(?:include|extends|import|from)\b.*?%\}", re.S)
_TAG_START = re.compile(r"<(?:link|script)\b[^<>]*$", re.I)
_TAG_END = re.compile(r"[^<>]*>(?:\s*</script>)?", re.I)
_BRANCHES = ("if", "for", "macro", "block", "call", "filter", "with", "autoescape")


@dataclass
class NewFile:
    """만들 템플릿 하나. ``wrong`` 이 하나라도 있으면 아무것도 만들지 않는다."""

    cut: Cut
    text: str
    wrong: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


class Swapper:
    """옛 파일 하나의 글에서 템플릿 이름과 싣는 줄을 표대로 바꾼다. 줄 수는 그대로 두고, 뺀 줄은 빈 글로 남긴다."""

    def __init__(self, table: TemplateTable, text: str) -> None:
        self.table, self.text = table, text
        self.edits: list[tuple[int, int, str]] = []

    def lines(self) -> list[str]:
        self._names()
        self._assets()
        lines = lines_of(self.text)
        starts = [0]
        for line in lines:
            starts.append(starts[-1] + len(line))
        for start, end, new in sorted(self.edits, reverse=True):
            at = next(number for number in range(len(lines)) if starts[number + 1] > start)
            while end > starts[at + 1]:  # 여러 줄에 걸친 태그는 뒤 줄부터 지운다
                last = next(number for number in range(len(lines)) if starts[number + 1] >= end)
                lines[last] = lines[last][end - starts[last]:]
                end = starts[last]
            lines[at] = lines[at][:start - starts[at]] + new + lines[at][end - starts[at]:]
        return lines

    def _names(self) -> None:
        for tag in _CALL.finditer(self.text):
            for name in re.finditer(r"(['\"])([^'\"]+)\1", tag[0]):
                if new := self.table.names.get(name[2]):
                    self.edits.append((tag.start() + name.start(2), tag.start() + name.end(2), new))

    def _assets(self) -> None:
        """싣는 길을 바꾼다. 같은 묶음을 같은 갈래에서 또 싣는 줄과 빈 글로 적은 줄은 뺀다."""
        if not self.table.assets:
            return
        marks = [(at, name) for at, name in _branch_marks(self.text)]
        loaded: list[set[str]] = [set()]
        direct = {found.start("path"): found for found in _ASSET.finditer(self.text)}
        spots = [(found.start("path"), found) for found in _ANY_ASSET.finditer(self.text)]
        for at, mark in sorted([*marks, *spots], key=lambda pair: pair[0]):
            if isinstance(mark, str):
                _turn(loaded, mark)
                continue
            old = mark["path"]
            new = self.table.assets.get(old, old)
            again = new in loaded[-1] and new in self.table.assets.values()
            if at in direct:
                loaded[-1].add(new)
            tag = self._tag(direct[at]) if at in direct and (again or not new) else None
            if tag:
                self.edits.append((*tag, ""))
            elif new and new != old:
                self.edits.append((mark.start("path"), mark.end("path"), new))

    def _tag(self, value: re.Match[str]) -> tuple[int, int] | None:
        """이 값을 싣는 태그의 자리. 태그만 있는 줄이면 줄째."""
        before = _TAG_START.search(self.text, max(0, self.text.rfind("<", 0, value.start())), value.start())
        after = _TAG_END.match(self.text, value.end())
        if not before or not after:
            return None
        start, end = before.start(), after.end()
        left = self.text.rfind("\n", 0, start) + 1
        rest = re.compile(r"[ \t]*(?:\r?\n|$)").match(self.text, end)
        if not self.text[left:start].strip(" \t") and rest:
            return left, rest.end()
        return start, end


def _branch_marks(text: str) -> Iterator[tuple[int, str]]:
    """if · for 같은 갈래가 시작하고 끝나는 자리. 글자 속의 가짜 태그에 속지 않게 Jinja 가 나눈 낱말로 본다."""
    at, opened = 0, False
    source = text.replace("\r\n", "\n")
    for _, kind, value in ENV.lex(source):
        at = max(source.find(value, at), at)
        if opened and kind == "name":
            yield at + source.count("\n", 0, at) * ("\r\n" in text), value
            opened = False
        opened = kind == "block_begin" or (opened and kind == "whitespace")
        at += len(value)


def _turn(loaded: list[set[str]], word: str) -> None:
    """갈래에 들어가거나 나온다."""
    if word in _BRANCHES:
        loaded.append(set(loaded[-1]))
    elif word in ("elif", "else") and len(loaded) > 1:
        loaded[-1] = set(loaded[-2])
    elif word.removeprefix("end") in _BRANCHES and len(loaded) > 1:
        loaded.pop()


class Mover:
    """표대로 새 템플릿의 글을 만들고, 쓰기 전에 옛것과 견준다."""

    def __init__(self, table: TemplateTable, tree: Tree) -> None:
        self.table, self.tree = table, tree
        self._lines: dict[str, list[str]] = {}
        self.wrong: list[str] = []

    def build(self) -> list[NewFile]:
        """새 파일을 모두 만든다. 글로 쓰지는 않는다."""
        files = [NewFile(cut, self._text(cut)) for cut in self.table.cuts]
        judge = Judge(self.table, self.tree, self.tree, {new.cut.new: new.text for new in files})
        for new in files:
            result = judge.of(new.cut)
            if result.verdict == DIFFERENT:
                new.wrong += result.why
            elif result.verdict != SAME:
                new.notes += [f"[{result.verdict}] {line}" for line in result.why]
            new.notes += self._notes(judge, new)
        self.wrong = [f"{result.old} 에서 떼면: {line}" for result in judge.results() if result.new.startswith("(")
                      and result.verdict == DIFFERENT for line in result.why]
        return files

    def _text(self, cut: Cut) -> str:
        if cut.old not in self._lines:
            self._lines[cut.old] = Swapper(self.table, self.tree.raw(cut.old).removeprefix("\ufeff")).lines()
        lines = self._lines[cut.old]
        first, last = (1, len(lines)) if cut.whole else (cut.first, cut.last)
        body = with_includes(lines[first - 1:last], self.table.inside(cut), first)
        before, after = "".join(lines[:first - 1]).rstrip(), "".join(lines[last:]).lstrip()
        end = "\r\n" if "\r\n" in body else "\n"
        trims = before.endswith(CLOSES)
        about = (cut.about or f"{cut.place} 에서 옮김.") if cut.about or trims else ""
        head = f"{{# {about}{end}{'-' if trims else ''}#}}" if about else ""
        return head + body + ("{#- #}" if after.startswith(OPENS) else "")

    def _notes(self, judge: Judge, new: NewFile) -> Iterator[str]:
        count = len(lines_of(new.text))
        if count > LONGEST_FILE:
            yield f"{count}줄. 한 파일은 {LONGEST_FILE}줄까지이니 줄 범위로 더 나눌 것"
        try:
            page = judge.new.page(new.cut.new)
        except Broken:
            return
        yield from (f"한 화면에서 두 번 싣는 묶음: {name}" for name in loads_twice(page))
        for path in dict.fromkeys(HOME + old for _, old in page.calls if old):
            if not judge.new.has(path):
                yield f"부르는 템플릿이 없음: {path}"
        if not new.cut.whole and not any(other.holds(new.cut) for other in self.table.cuts):
            yield f"옛 파일은 그대로임. 떼어 낸 자리에 include 를 넣은 둘레도 옮기려면 표에 {new.cut.old} 를 적을 것"


def report(files: list[NewFile], wrong: list[str], show: bool) -> Iterator[str]:
    """만들 파일마다 무엇이 들어가고 무엇이 막혔는지."""
    for new in files:
        yield f"{new.cut.new}  {len(lines_of(new.text))}줄 ← {new.cut.place}"
        yield from (f"  풀어야 함: {line}" for line in new.wrong)
        yield from (f"  눈으로 볼 것: {line}" for line in new.notes)
        if show:
            yield "\n" + new.text
    yield from (f"  풀어야 함: {line}" for line in wrong)


def main(argv: list[str] | None = None, root: Path = ROOT) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("table", type=Path)
    parser.add_argument("--write", action="store_true", help="파일을 만든다")
    parser.add_argument("--force", action="store_true", help="이미 있는 새 파일도 덮는다")
    parser.add_argument("--show", action="store_true", help="만들 글을 모두 본다")
    args = parser.parse_args(argv)
    tree = Tree(root)
    try:
        mover = Mover(read_templates(args.table, tree), tree)
        files = mover.build()
    except (TableError, Broken) as err:
        print(err)
        return 1
    print("\n".join(report(files, mover.wrong, args.show)))
    if mover.wrong or any(new.wrong for new in files):
        print("\n만들지 않았습니다. 먼저 풀 것")
        return 1
    return write(files, root, args.force) if args.write else 0


def write(files: list[NewFile], root: Path, force: bool) -> int:
    """파일로 쓴다. 하나라도 이미 있으면 아무것도 쓰지 않는다."""
    there = [new.cut.new for new in files if (root / new.cut.new).exists()]
    if there and not force:
        print("\n이미 있는 파일이라 덮지 않음: " + ", ".join(there))
        return 1
    for new in files:
        (root / new.cut.new).parent.mkdir(parents=True, exist_ok=True)
        (root / new.cut.new).write_bytes(new.text.encode("utf-8"))
    print("\n만든 파일: " + ", ".join(new.cut.new for new in files))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
