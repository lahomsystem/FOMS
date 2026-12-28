"""옛 템플릿과 새 템플릿을 한 짝씩 견준다. 옮기는 도구도 만들 글을 쓰기 전에 이것으로 먼저 본다."""
from __future__ import annotations

import difflib
import re
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from pathlib import Path

from jinja2 import nodes

from tools.qa.code_tree import Tree
from tools.qa.template_scope import Tracer, reasons
from tools.qa.template_table import HOME, Cut, TemplateTable, lines_of
from tools.qa.template_tree import ENV, TEXT, Broken, Edge, Event, Page, Shelf, Slice, constant, exact, spaced

SAME, DECLARED, SPACES, REORDERED, DIFFERENT, GONE, NEW = "같음", "표대로만 다름", "빈칸만 다름", "차례만 다름", "다름", "없어짐", "새것"
#: 차례만 다름은 CSS 에서만 쓴다.
VERDICTS = (SAME, DECLARED, SPACES, REORDERED, DIFFERENT, GONE, NEW)
#: 앞뒤의 빈칸을 지우는 꼴.
OPENS, CLOSES = ("{%-", "{{-", "{#-"), ("-%}", "-}}", "-#}")
_ORDER = {verdict: at for at, verdict in enumerate(VERDICTS)}


@dataclass
class Result:
    """짝 하나의 판정. ``why`` 는 사람이 볼 까닭과 다른 자리."""

    old: str
    new: str
    verdict: str = SAME
    lines: int = 0
    why: list[str] = field(default_factory=list)

    def worsen(self, verdict: str, *why: str) -> None:
        self.verdict = max(self.verdict, verdict, key=_ORDER.__getitem__)
        self.why += why


def include_line(name: str, before: str = "", after: str = "", end: str = "\n") -> str:
    """조각이 있던 자리에 넣을 줄. ``before`` · ``after`` 는 빈칸을 지우는 ``-`` 다."""
    return f"{{%{before} include '{name}' {after}%}}{end}"


def with_includes(lines: list[str], cuts: Iterable[Cut], first: int = 1) -> str:
    """``cuts`` 자리를 include 로 바꾼 글. ``first`` 는 이 줄들의 첫 줄이 옛 파일의 몇 번째 줄인가다."""
    out = list(lines)
    for cut in cuts:
        start, stop = cut.first - first, cut.last - first
        body = "".join(lines[start:stop + 1])
        head = "-" if body.lstrip().startswith(OPENS) else ""
        tail = "-" if body.rstrip().endswith(CLOSES) else ""
        end = "" if stop == len(lines) - 1 and not body.endswith("\n") else "\r\n" if "\r\n" in body else "\n"
        out[start:stop + 1] = [include_line(cut.new.removeprefix(HOME), head, tail, end), *[""] * (stop - start)]
    return "".join(out)


class Judge:
    """표의 줄마다 판정한다.

    스위치 이름은 새 파일이 놓인 폴더 이름과 같다. 다른 구역의 갈림 줄은 벗기지 않는다.

    Args:
        extra: 아직 쓰지 않은 새 파일의 글. 옮기는 도구가 준다.
    """

    def __init__(self, table: TemplateTable, old: Tree, new: Tree, extra: dict[str, str] | None = None) -> None:
        self.table = table
        slices = {cut.place: Slice("".join(lines_of(old.raw(cut.old))[cut.first - 1:cut.last]), cut.old, cut.first)
                  for cut in table.cuts if not cut.whole}
        written = {path: Slice(text) for path, text in (extra or {}).items()}
        self.around = {f"{path} 의 둘레": Slice(with_includes(lines_of(old.raw(path)), cuts), path) for path, cuts in table.loose().items()}
        # 새 화면도 옛 공용 틀을 그대로 부르므로, 제 구역의 갈림 줄은 네 벌에서 똑같이 벗겨야 짝이 맞는다.
        own = frozenset(cut.new.split("/")[1] for cut in table.cuts)
        self.old = Shelf(old, slices, switches=own)
        self.moved = Shelf(old, slices, table.names, table.assets, own)
        self.new = Shelf(new, {**written, **self.around}, switches=own)
        self.named = Shelf(new, {**written, **self.around}, table.names, switches=own)  # 표에 없는 조각은 옛 이름으로 불러도 된다
        self.writing = extra is not None
        self.users = Users(new)
        self._facts: dict[tuple[str, str], Result] = {}
        self._tracers = {id(shelf): Tracer(shelf) for shelf in (self.old, self.new)}

    def results(self) -> list[Result]:
        found = [self.of(cut) for cut in self.table.cuts]
        for around, part in self.around.items():
            result = self._pair(part.path, around)
            if result.verdict != SAME:
                found.append(Result(part.path, "(둘레는 옮기지 않고 떼기만 함)", result.verdict, 0, result.why))
        return found

    def of(self, cut: Cut) -> Result:
        lines = len(lines_of(self.old.text(cut.place if not cut.whole else cut.old)))
        if not self.new.has(cut.new):
            return Result(cut.place, cut.new, GONE, lines)
        found = self._pair(cut.place if not cut.whole else cut.old, cut.new)
        return Result(cut.place, cut.new, found.verdict, lines, found.why)

    def _pair(self, old: str, new: str) -> Result:
        """짝 하나. extends · import 로 부르는 템플릿까지 따라가 견준다."""
        if (old, new) in self._facts:
            return self._facts[old, new]
        result = self._facts[old, new] = Result(old, new)  # 서로 부르면 같다고 치고, 다른 것은 그 짝에서 드러난다
        try:
            before, after = self.old.page(old), self.new.page(new)
            self._compare(result, before, after)
            if result.verdict != DIFFERENT:
                self._edges(result, before, after)
            self._calls(result, before, after)
        except Broken as err:
            result.worsen(DIFFERENT, str(err))
        return result

    def _compare(self, result: Result, before: Page, after: Page) -> None:
        was, now = exact(before.events), exact(after.events)
        if _keys(was) == _keys(now):
            return
        moved, after = self.moved.page(before.root.path), self.named.page(after.root.path)
        now = exact(after.events)
        want = exact(moved.events)
        if _keys(want) == _keys(now):
            result.worsen(DECLARED, *self._differences(was, now, "표대로"))
        elif _keys(spaced(moved.events)) == _keys(spaced(after.events)):
            result.worsen(SPACES, *self._differences(want, now, "빈칸"))
            result.why += [line for line in self._differences(was, want, "표대로") if line.startswith("표대로 -")]
        else:
            result.worsen(DIFFERENT, *self._differences(spaced(moved.events), spaced(after.events), ""))

    def _differences(self, old: list[Event], new: list[Event], note: str) -> Iterator[str]:
        """다른 자리마다 옛 줄(-)과 새 줄(+)."""
        head = 0
        while head < min(len(old), len(new)) and old[head].key == new[head].key:
            head += 1
        tail = 0
        while tail < min(len(old), len(new)) - head and old[-1 - tail].key == new[-1 - tail].key:
            tail += 1
        one, two = old[head:len(old) - tail], new[head:len(new) - tail]
        for tag, a, b, c, d in difflib.SequenceMatcher(None, _keys(one), _keys(two), autojunk=False).get_opcodes():
            if tag == "equal":
                continue
            label = f"{note} " if note else ""
            yield from (f"{label}- {line}" for line in self._show(self.old, one[a:b], note == "빈칸"))
            yield from (f"{label}+ {line}" for line in self._show(self.new, two[c:d], note == "빈칸"))

    @staticmethod
    def _show(shelf: Shelf, events: list[Event], bare: bool) -> Iterator[str]:
        """사건들이 놓인 줄의 원문. 같은 줄은 한 번만 적는다."""
        for path, line in dict.fromkeys((event.path, event.line) for event in events):
            texts = shelf.text(path).split("\n") if shelf.has(path) else []
            text = texts[line - 1].rstrip("\r") if line <= len(texts) else ""
            yield f"{shelf.where(path, line)}  {repr(text) if bare else text.strip()[:160]}"

    def _edges(self, result: Result, before: Page, after: Page) -> None:
        """한쪽에만 있는 include 가 뜻을 바꾸지 않는지 본다."""
        left = list(before.edges)
        for edge in after.edges:
            names = (edge.name,)
            twin = next((one for one in left if (one.start, one.end) == (edge.start, edge.end)
                         and (one.name in names or self.table.names.get(one.name) in names)), None)
            if twin:
                left.remove(twin)
            edge.joined = twin is None
        for edge in left:
            edge.joined = True
        for shelf, page in ((self.old, before), (self.new, after)):
            for holder in [page.root, *(edge for edge in page.edges if not edge.joined)]:
                result.worsen(*(self._unsafe(shelf, holder) or (SAME,)))

    def _unsafe(self, shelf: Shelf, holder: Edge) -> list[str]:
        """``holder`` 안에서 짝이 없는 include 가운데 뜻이 달라지는 것."""
        if not any(kid.joined for kid in holder.kids.values()):
            return []
        trace = self._tracers[id(shelf)].trace(holder)
        names = {holder.name, *(self.table.names.get(name, name) for name in [holder.name]),
                 *(old for old, new in self.table.names.items() if new == holder.name)}
        if part := shelf.extra.get(holder.path):
            names.add(part.path.removeprefix(HOME) or holder.name)
        lines = [f"include '{edge.name}' ({shelf.where(edge.holder.path if edge.holder else '', edge.line)}): {why}"
                 for edge in trace.spots for why in reasons(trace, edge, lambda: self.users.of(frozenset(names)))]
        return [DIFFERENT, *lines] if lines else []

    def _calls(self, result: Result, before: Page, after: Page) -> None:
        """펼치지 않은 템플릿도 짝을 지어 견준다."""
        for (_, old), (_, new) in zip(before.calls, after.calls, strict=False):
            if not old or not new or not self.old.has(HOME + old):
                continue
            if not self.new.has(HOME + new):
                if not self.writing:
                    result.worsen(DIFFERENT, f"부르는 템플릿이 없음: {HOME}{new}")
                continue
            found = self._pair(HOME + old, HOME + new)
            if found.verdict != SAME:
                result.worsen(found.verdict, f"부르는 템플릿이 {found.verdict}: {HOME}{old} → {HOME}{new}", *(f"  {line}" for line in found.why))


def _keys(events: Iterable[Event]) -> list[tuple[str, str]]:
    return [event.key for event in events]


class Users:
    """한 템플릿에서 이름을 꺼내 쓰는 곳을 저장소에서 찾는다."""

    def __init__(self, tree: Tree) -> None:
        self.root = tree.root
        self._texts: dict[str, str] | None = None
        self._python: list[str] = []

    def _load(self) -> dict[str, str]:
        if self._texts is None:
            home = self.root / HOME
            self._texts = {path.relative_to(home).as_posix(): path.read_text(encoding="utf-8") for path in sorted(home.rglob("*.html"))}
            self._python = [text for path in sorted(Path(self.root, "foms").rglob("*.py"))
                            if "get_template_attribute" in (text := path.read_text(encoding="utf-8"))]
        return self._texts

    def of(self, names: frozenset[str]) -> frozenset[str]:
        """``names`` 를 extends 하거나 import 하는 템플릿, 매크로를 직접 꺼내는 파이썬이 쓰는 이름을 넉넉히 모은다."""
        texts = self._load()
        found: set[str] = set()
        seen, waiting = set(names), set(names)
        while waiting:
            wanted = re.compile("|".join(re.escape(name) for name in waiting))
            waiting = set()
            for name, text in texts.items():
                if name in seen or not wanted.search(text):
                    continue
                used, extends = self._taken(text, wanted)
                found |= used
                if extends:
                    seen.add(name)
                    waiting.add(name)
        for text in self._python:
            if any(name in text for name in names):
                found |= set(re.findall(r"[\"'](\w+)[\"']", text))
        return frozenset(found)

    @staticmethod
    def _taken(text: str, wanted: re.Pattern[str]) -> tuple[set[str], bool]:
        used: set[str] = set()
        extends = False
        try:
            tree = ENV.parse(text)
        except Exception:  # noqa: BLE001 - 못 읽는 남의 템플릿 때문에 멈추지 않는다
            return used, False
        for node in tree.find_all((nodes.Extends, nodes.Import, nodes.FromImport)):
            if constant(node) and not wanted.fullmatch(constant(node)):
                continue
            extends = extends or isinstance(node, nodes.Extends)
            if isinstance(node, nodes.FromImport):
                used |= {name[0] if isinstance(name, tuple) else name for name in node.names}
            else:
                used |= {each.name for each in tree.find_all(nodes.Name)} | {each.attr for each in tree.find_all(nodes.Getattr)}
        return used, extends


def newcomers(table: TemplateTable, new: Tree) -> list[Result]:
    """표에 없는 새 템플릿. 새 파일들이 놓인 폴더에서 찾는다."""
    known = {cut.new for cut in table.cuts}
    folders = sorted({cut.new.rpartition("/")[0] for cut in table.cuts})
    paths = [path.relative_to(new.root).as_posix() for folder in folders for path in sorted((new.root / folder).glob("*.html"))]
    return [Result("", path, NEW) for path in paths if path not in known and folder_is_new(path, table)]


def folder_is_new(path: str, table: TemplateTable) -> bool:
    """옛 파일이 섞인 폴더가 아닌가."""
    return path.rpartition("/")[0] not in {cut.old.rpartition("/")[0] for cut in table.cuts}


def loads_twice(page: Page) -> list[str]:
    """한 화면에서 두 번 넘게 싣는 새 묶음."""
    names = [found[1] for event in page.events if event.kind != TEXT and (found := re.search(r"value='(dist/[^']+)'", event.text))]
    return sorted({name for name in names if names.count(name) > 1})
