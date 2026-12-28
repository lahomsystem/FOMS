"""옮긴 코드가 옛 코드와 같은지 증명하고, 증명하지 못한 것을 드러낸다.

    python -X utf8 tools/qa/same_code.py <옮길 표.json> [--old <깃 커밋 또는 폴더>] [--show]

``--old`` 를 안 적으면 지금 폴더에 남아 있는 옛 코드와 견준다. 옛 코드를 지운 뒤에는 지우기 전 커밋을 적는다.
표는 move_code.py 가 쓰는 그 표다. 새 코드를 고친 뒤에도 표는 그대로 두고 다시 돌린다.

판정
    같음            글자와 뜻이 같고, 부르는 것도 하나하나 끝까지 같다. 함수 안의 import 를 파일 위로 올린 것은 따로 센다.
    주석만 다름     설명글 · 주석 · 타입 표기만 다르다.
    표대로만 다름   표의 keep_calling · drop_decorators · after 에 적은 것만 다르다. 그 바꿈 하나하나를 사람이 한 번 보면 된다.
    부르는 것이 다름  몸은 같은데 부르는 것 가운데 다르거나 증명되지 않은 것이 있다.
    다름            몸이 다르다. 사람이 고친 것이니 같은 자료를 넣어 답을 견주는 시험이 있어야 한다.
    없어짐          새 자리에 그 이름이 없다. 새로 썼거나 빠뜨린 것이다.
    새것            옛 짝이 없는 함수.

종료 코드: 0 견주기를 마침(다른 것이 있어도) · 1 표가 틀림.
"""
from __future__ import annotations

import argparse
import difflib
import sys
from collections import Counter
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from tools.qa.code_eyes import every_eye, is_changeable  # noqa: E402
from tools.qa.code_names import Import  # noqa: E402
from tools.qa.code_shape import Ref, comments, decorator_name, shape_of, source_of  # noqa: E402
from tools.qa.code_tree import Module, Target, Tree, Unit  # noqa: E402
from tools.qa.move_table import Place, Table, TableError, read_table  # noqa: E402
from tools.qa.old_loggers import same_logger  # noqa: E402

SAME, NOTES, DECLARED, CALLS = "같음", "주석만 다름", "표대로만 다름", "부르는 것이 다름"
DIFFERENT, GONE, NEW = "다름", "없어짐", "새것"
VERDICTS = (SAME, NOTES, DECLARED, CALLS, DIFFERENT, GONE, NEW)
#: 증명된 정도. 부르는 것 가운데 가장 나쁜 것을 따라간다.
PROVEN, AS_TABLE, UNPROVEN = 0, 1, 2
Pair = tuple[Place, Place]
Needs = list[tuple[Ref, Ref]]


@dataclass
class Fact:
    """짝 하나를 따로 떼어 보고 안 것. 부르는 것이 같은지는 아직 모른다.

    Attributes:
        needs: 이 짝이 같으려면 서로 같아야 하는 이름들.
        type_needs: 타입 표기에서만 쓰는 이름까지 넣은 것.
        lifted: 함수 안의 import 자리가 달라졌는가.
    """

    kind: str
    needs: Needs = field(default_factory=list)
    type_needs: Needs = field(default_factory=list)
    level: int = PROVEN
    lifted: bool = False


@dataclass(frozen=True)
class Result:
    """짝 하나의 판정."""

    old: Place | None
    new: Place
    verdict: str
    kind: str
    lines: int
    lifted: bool = False
    why: tuple[str, ...] = ()


class Judge:
    """옛 코드 한 벌과 새 코드 한 벌을 견준다."""

    def __init__(self, table: Table, old: Tree, new: Tree) -> None:
        self.table, self.old, self.new = table, old, new
        self.facts: dict[Pair, Fact] = {}

    def results(self) -> list[Result]:
        """표의 짝마다 판정하고, 옛 짝이 없는 새 함수를 뒤에 붙인다."""
        self._settle()
        return [*(self._result(pair) for pair in self.table.moves.items()), *self._new_ones()]

    def every_pair(self) -> dict[Pair, Result]:
        """표의 짝과, 표에 없어도 그 짝들이 부르는 짝까지 모두의 판정."""
        self._settle()
        return {pair: self._result(pair) for pair in self.facts}

    def unproven(self, pair: Pair) -> dict[str, Pair | None]:
        """이 짝이 부르는 것 가운데 같다고 증명되지 않은 것. 값은 그것을 이루는 짝이고, 짝지을 수 없으면 None."""
        return {f"{need[0].text} → {need[1].target}": self._pair(need) for need in self.facts[pair].needs if self._level(need) == UNPROVEN}

    def _settle(self) -> None:
        """짝을 하나씩 떼어 본 뒤, 부르는 것까지 따라가 증명된 정도를 정한다."""
        waiting: list[Pair] = list(self.table.moves.items())
        while waiting:
            pair = waiting.pop()
            if pair not in self.facts:
                self.facts[pair] = self._fact(pair)
                waiting += [p for need in self.facts[pair].type_needs + self.facts[pair].needs if (p := self._pair(need))]
        self._spread()

    def _spread(self) -> None:
        """부르는 것이 증명되지 않으면 부르는 쪽도 증명되지 않는다. 더 바뀌는 것이 없을 때까지 옮긴다."""
        changed = True
        while changed:
            changed = False
            for fact in self.facts.values():
                level = max([fact.level, *map(self._level, fact.needs)])
                changed, fact.level = changed or level > fact.level, level

    def _unit(self, tree: Tree, place: Place) -> tuple[Module, Unit] | None:
        module = tree.file(place.path)
        return (module, module.units[place.name]) if module and place.name in module.units else None

    def _fact(self, pair: Pair) -> Fact:
        before, after = self._unit(self.old, pair[0]), self._unit(self.new, pair[1])
        if not before or not after:
            return Fact(GONE, level=UNPROVEN)
        names = [unit.names.index(place.name) for (_, unit), place in zip((before, after), pair)]
        dropped = self.table.drop_decorators
        whole = [shape_of(self.old, *before, dropped=dropped), shape_of(self.new, *after)]
        loose = [shape_of(self.old, *before, loose=True, dropped=dropped), shape_of(self.new, *after, loose=True)]
        if loose[0].text != loose[1].text or names[0] != names[1] or self._second_copy(pair, before[1]):
            return Fact(NOTES, level=AS_TABLE) if same_logger(before, after) else Fact(DIFFERENT, level=UNPROVEN)
        notes = [comments(source_of(*side)) for side in (before, after)]
        same = whole[0].text == whole[1].text and notes[0] == notes[1]
        decorators = [decorator_name(d) for node in before[1].nodes for d in getattr(node, "decorator_list", [])]
        return Fact(SAME if same else NOTES, list(zip(loose[0].refs, loose[1].refs)),
                    list(zip(whole[0].refs, whole[1].refs)) if same else [],
                    AS_TABLE if {*decorators} & {*dropped} else PROVEN,
                    len(before[1].uses.lazy) != len(after[1].uses.lazy))

    def _second_copy(self, pair: Pair, unit: Unit) -> bool:
        """표에 없는 짝인데 값을 담는 상수가 두 자리에 따로 있다. 글자가 같아도 같은 그릇이 아니다."""
        return pair[0] != pair[1] and self.table.home(pair[0]) != pair[1] and is_changeable(unit)

    def _pair(self, need: tuple[Ref, Ref]) -> Pair | None:
        """견줘 봐야 아는 짝. 같은 폴더의 같은 자리면 볼 것도 없이 같다."""
        old, new = need[0].target, need[1].target
        if old.kind != "unit" or new.kind != "unit" or (self.old is self.new and old == new):
            return None
        return _place(old), _place(new)

    def _level(self, need: tuple[Ref, Ref]) -> int:
        old, new = need
        pair = self._pair(need)
        level = self.facts[pair].level if pair else PROVEN if old.target == new.target else UNPROVEN
        return min(level, AS_TABLE) if self._declared(old, new) else level

    def _declared(self, old: Ref, new: Ref) -> bool:
        """표에 적은 대로 불러오는 곳을 바꾼 것인가. 앞 표가 옮긴 것이 옛것과 같은지는 앞 표를 견줄 때 본다."""
        if old.target.kind == "unit" and self.table.moved_before.get(_place(old.target)) == _place(new.target):
            return True
        module, _, name = self.table.redirect(old.asked).rpartition(".")
        return bool(module) and self.new.resolve(Import(module, name)) == new.target

    def _result(self, pair: Pair) -> Result:
        fact = self.facts[pair]
        old, unit = self._unit(self.old, pair[0]) or (None, None)
        assert old and unit  # 표를 읽을 때 옛 이름이 있는지 보았다
        lines = source_of(old, unit).count("\n")
        verdict, why = fact.kind, ()
        if fact.kind == DIFFERENT:
            why = tuple(self._difference(pair))
        elif fact.kind != GONE and fact.level:
            verdict = DECLARED if fact.level == AS_TABLE else CALLS
            why = tuple(dict.fromkeys(f"{a.text} → {b.target}" for a, b in fact.needs if self._level((a, b))))
        elif fact.kind == SAME and any(map(self._level, fact.type_needs)):
            verdict = NOTES
        return Result(*pair, verdict, unit.kind, lines, fact.lifted, why)

    def _difference(self, pair: Pair) -> Iterator[str]:
        sides = [self._unit(tree, place) for tree, place in zip((self.old, self.new), pair)]
        texts = [source_of(*side).splitlines() for side in sides if side]
        yield from (line for line in difflib.unified_diff(*texts, lineterm="", n=0) if not line.startswith(("---", "+++", "@@")))

    def _new_ones(self) -> Iterator[Result]:
        known = {*self.table.moves.values(), *self.table.moved_before.values(), *self._loggers()}
        for path in self._new_files():
            module = self.new.file(path)
            for name, unit in module.units.items() if module else ():
                if Place(path, name) not in known:
                    yield Result(None, Place(path, name), NEW, unit.kind, source_of(module, unit).count("\n"))

    def _loggers(self) -> Iterator[Place]:
        """새 파일마다 옛 이름으로 둔 로거. 옛 파일에 있던 것이라 새로 생긴 것이 아니다."""
        for old, new in self.facts:
            before, after = self._unit(self.old, old), self._unit(self.new, new)
            if before and after and same_logger(before, after):
                yield new

    def _new_files(self) -> list[str]:
        """표의 새 파일과, 그 구역 폴더에 있는 다른 파일까지."""
        areas = {"/".join(path.split("/")[:3]) for path in self.table.about if path.startswith("foms/areas/")}
        inside = {f.relative_to(self.new.root).as_posix() for area in areas for f in (self.new.root / area).rglob("*.py")}
        return sorted({*self.table.about, *inside})


def _place(target: Target) -> Place:
    return Place(target.place, target.name)


def summary(results: Iterable[Result]) -> list[str]:
    """끝에 찍는 셈. 함수와 클래스를 세고, 상수는 따로 센다."""
    results = list(results)
    out = []
    for title, chosen in (("함수 · 클래스", [r for r in results if r.kind != "상수"]), ("상수", [r for r in results if r.kind == "상수"])):
        count, lines = Counter(r.verdict for r in chosen), Counter[str]()
        for result in chosen:
            lines[result.verdict] += result.lines
        moved = [r for r in chosen if r.verdict != NEW]
        parts = " · ".join(f"{verdict} {count[verdict]}({lines[verdict]}줄)" for verdict in VERDICTS if count[verdict] or verdict == SAME)
        out.append(f"옛 {title} {len(moved)}개({sum(r.lines for r in moved)}줄) 가운데 {parts}")
    lifted = [r for r in results if r.lifted and r.verdict in (SAME, NOTES, DECLARED)]
    if lifted:
        out.append(f"이 가운데 함수 안의 import 를 옮긴 것 {len(lifted)}개: 이름이 가리키는 것은 같고, 읽는 때만 다르다")
    return out


def report(results: list[Result], show: bool) -> Iterator[str]:
    """짝마다 한 줄. 같은 것은 ``show`` 일 때만 적는다."""
    for result in results:
        if result.verdict == SAME and not show:
            continue
        yield f"[{result.verdict}] {result.old} → {result.new}" if result.old else f"[{result.verdict}] {result.new}"
        limit = len(result.why) if show else 8
        yield from (f"      {line}" for line in result.why[:limit])
        if len(result.why) > limit:
            yield f"      … {len(result.why) - limit}줄 더 있음(--show 로 모두 보기)"


def old_tree(where: str, new: Tree) -> Tree:
    """옛 코드가 있는 곳. 폴더면 그 폴더, 아니면 커밋으로 읽는다."""
    if not where:
        return new
    return Tree(Path(where).resolve()) if Path(where).is_dir() else Tree(new.root, where)


def main(argv: list[str] | None = None, root: Path = ROOT) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("table", type=Path)
    parser.add_argument("--old", default="", help="옛 코드가 있는 깃 커밋이나 폴더")
    parser.add_argument("--show", action="store_true", help="같은 것까지 모두, 다른 줄도 모두 보기")
    args = parser.parse_args(argv)
    new = Tree(root)
    try:
        old = old_tree(args.old, new)
        table = read_table(args.table, old)
    except (TableError, LookupError) as err:
        print(err)
        return 1
    results = Judge(table, old, new).results()
    print("\n".join(report(results, args.show)))
    if eyes := every_eye(root, old, table):
        print("\n눈으로 볼 것\n" + "\n".join(f"  - {line}" for line in eyes))
    print("\n" + "\n".join(summary(results)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
