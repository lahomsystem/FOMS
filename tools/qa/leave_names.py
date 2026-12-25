"""몸을 새 자리로 옮긴 옛 파일에 이름만 남긴다.

    python -X utf8 tools/qa/leave_names.py <옮긴 표.json 또는 표 폴더 …> [--write]

``--write`` 를 안 적으면 어떻게 바뀌는지 보여만 준다. 새 파일을 먼저 만들어 두고 돌린다.

남기는 꼴은 도구가 고른다.
    통째로 가리킴     새 파일 하나로 이름 그대로 다 갔을 때. 옛 이름으로 불러도 새 모듈이 온다.
    다시 내보냄       여럿으로 갈렸거나 이름이 바뀌었을 때, 패키지의 ``__init__.py`` 일 때, ``python -m`` 으로 켜는 파일일 때.
                    ``python -m`` 으로 켜면 그 파일의 이름이 ``__main__`` 이라, 통째로 가리켜서는 새 파일이 돌지 않는다.

바꾸면 동작이 달라질 곳이 하나라도 있으면 아무 파일도 고치지 않고 까닭을 말한다.
사람이 고쳐 도구가 같다고 증명하지 못하는 함수는 표 옆의 exceptions.tsv 에 적는다(꼴은 moved_tables.py).

종료 코드: 0 바꿀 수 있음(또는 바꿈) · 1 표가 틀렸거나 바꾸면 안 됨.
"""
from __future__ import annotations

import argparse
import ast
import sys
from collections.abc import Iterator
from dataclasses import dataclass
from functools import cached_property
from os.path import commonpath
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from tools.qa.code_names import Import, uses_of  # noqa: E402
from tools.qa.code_tree import Module, Tree, Unit  # noqa: E402
from tools.qa.move_table import Place, TableError  # noqa: E402
from tools.qa.moved_tables import BY_HAND, MovedTables, read_tables  # noqa: E402
from tools.qa.old_callers import ALL, Asked, callers, dotted_of, loaded_with  # noqa: E402
from tools.qa.same_code import AS_TABLE, DECLARED, DIFFERENT, GONE, NOTES, SAME, Fact, Judge, Pair  # noqa: E402

LONGEST_LINE = 120


class HandJudge(Judge):
    """부르는 것 가운데 이미 괜찮다고 아는 것 때문에 부르는 쪽까지 의심하지 않는다.

    손으로 나눈 것은 사람이 견줬고, logger 는 파일마다 제 것을 두는 것이 맞다.
    """

    by_hand: frozenset[Place] = frozenset()

    def _fact(self, pair: Pair) -> Fact:
        fact = super()._fact(pair)
        if pair[0] in self.by_hand:
            return Fact(GONE if fact.kind == GONE else DIFFERENT, level=AS_TABLE)
        both = [found[1] for tree, place in zip((self.old, self.new), pair) if (found := self._unit(tree, place))]
        return Fact(NOTES, level=AS_TABLE) if len(both) == 2 and all(map(_is_logger, both)) else fact


@dataclass
class OldFile:
    """이름만 남길 옛 파일 하나.

    Attributes:
        homes: 옛 이름 → 새 자리.
        asked: 도는 코드가 이 파일에 묻는 이름.
        thinned: 이번에 함께 얇아지는 옛 파일 → 그 파일이 부르게 될 새 파일.
    """

    module: Module
    homes: dict[str, Place]
    asked: Asked
    new: Tree
    thinned: dict[str, set[str]]

    @cached_property
    def units(self) -> list[Unit]:
        return list({unit.names: unit for unit in self.module.units.values()}.values())

    @cached_property
    def starter(self) -> list[ast.stmt]:
        """``python -m`` 으로 켤 때만 도는 토막."""
        return [node for node in self.module.loose if isinstance(node, ast.If) and "__main__" in ast.unparse(node.test)]

    @cached_property
    def read(self) -> dict[str, str]:
        """이 파일이 계속 들고 있어야 하는 이름 → 묻는 곳."""
        own = uses_of(self.starter, self.module.package).names() if self.starter else set()
        return {**dict.fromkeys(own, f"{self.module.path} 의 python -m 토막"), **self.asked.read}

    @cached_property
    def borrowed(self) -> dict[str, Import]:
        """옛 파일이 가져다 쓰던 이름 가운데, 남들이 이 파일을 거쳐 쓰는 것."""
        return {name: source for name, source in self.module.imports.items()
                if name in self.read and name not in self.module.units and not source.typing_only}

    @cached_property
    def whole(self) -> str:
        """통째로 가리켜도 되면 그 새 파일, 아니면 빈 글."""
        homes = {place.path for place in self.homes.values()}
        if len(homes) != 1 or self.starter or self.module.path.endswith("__init__.py"):
            return ""
        home = homes.pop()
        module = self.new.file(home)
        package, _, name = dotted_of(home).rpartition(".")
        kept = module and all(self.new.named(module, name) for name in self.borrowed)
        plain = all(old == place.name for old, place in self.homes.items())
        return home if kept and plain and self.new.resolve(Import(package, name)).place == home else ""


# 바꾸면 안 되는 까닭


def reasons(old: OldFile) -> Iterator[str]:
    """이 옛 파일에 이름만 남기면 동작이 달라지는 까닭."""
    yield from _left_behind(old)
    yield from _circles(old)
    yield from _split_values(old)
    if old.whole:
        return
    for name, where in old.asked.changed.items():
        yield f"도는 코드가 옛 파일의 이름을 바꿔 끼움: {name} — {where}. 새 자리에는 먹지 않는다"


def _left_behind(old: OldFile) -> Iterator[str]:
    path = old.module.path
    for name, unit in old.module.units.items():
        if name not in old.homes and name != "__all__" and (name in old.read or not _is_logger(unit)):
            yield f"옛 파일에만 남은 이름: {path}:{name}"
    for node in old.module.loose:
        if node not in old.starter:
            yield f"옛 파일을 읽을 때 도는 줄이 남음: {path}:{node.lineno} — {ast.unparse(node).splitlines()[0][:100]}"
    if old.module.stars:
        yield f"옛 파일이 별표로 가져온 이름이 있음: {path} — {', '.join(old.module.stars)}"
    if ALL in old.read:
        yield f"옛 파일을 별표로 가져가는 곳: {old.read[ALL]}"


def _is_logger(unit: Unit) -> bool:
    """새 파일은 저마다 제 logger 를 두므로 옛 파일의 것은 남지 않아도 된다."""
    value = getattr(unit.nodes[-1], "value", None)
    return isinstance(value, ast.Call) and ast.unparse(value.func).endswith("getLogger")


def _circles(old: OldFile) -> Iterator[str]:
    """새 파일을 읽는 길에 옛 파일이 있으면, 옛 파일이 다시 덜 읽힌 새 파일을 부른다."""
    path = old.module.path
    for home in dict.fromkeys(place.path for place in old.homes.values()):
        module = old.new.file(home)
        sources = [*module.imports.values(), *(s for unit in module.units.values() for s in unit.uses.outer.values() if s)] if module else []
        if any(old.new.path_of(source.module) == path or old.new.resolve(source).place == path for source in sources):
            yield f"새 파일이 옛 파일에서 가져옴: {home} → {path}"
        elif way := _way(old, home):
            yield f"새 파일을 읽는 길에 옛 파일이 있음: {' → '.join(way)}"


def _way(old: OldFile, start: str) -> list[str]:
    """새 파일 ``start`` 를 읽을 때 옛 파일까지 이어지는 길. 없으면 빈 목록."""
    ways, waiting = {start: [start]}, [start]
    while waiting:
        here = waiting.pop(0)
        for path in sorted((old.thinned.get(here) or loaded_with(old.new, here)) - ways.keys()):
            ways[path] = [*ways[here], path]
            if path == old.module.path:
                return ways[path]
            waiting.append(path)
    return []


def _split_values(old: OldFile) -> Iterator[str]:
    """``global`` 로 고치는 값은 한 파일에만 있어야 한다. 가져다 쓰면 가져올 때의 값에 멈춘다."""
    for name in sorted({name for unit in old.units for name in unit.uses.rebound}):
        users = {unit.names[0] for unit in old.units if name in unit.uses.names()} | {name}
        files = sorted({old.homes[user].path for user in users if user in old.homes})
        if len(files) > 1:
            yield f"global 로 고치는 값이 여러 파일로 갈라짐: {old.module.path}:{name} — {', '.join(files)}"
        elif not old.whole and name in old.read:
            yield f"global 로 고치는 값을 옛 이름으로 읽는 곳: {name} — {old.read[name]}. 옛 이름에는 처음 값만 남는다"


def unproven(moved: MovedTables, tree: Tree, read: dict[str, dict[str, str]]) -> Iterator[str]:
    """옛것과 같다고 증명하지 못했고, 손으로 나눴다고 적지도 않은 것."""
    judge = HandJudge(moved.table, tree, tree)
    judge.by_hand = frozenset(moved.reasons[BY_HAND])
    for result in judge.results():
        if result.old is None or result.verdict in (SAME, NOTES, DECLARED):
            continue
        if result.old not in judge.by_hand:
            yield f"옛것과 같다고 증명하지 못함({result.verdict}): {result.old} → {result.new}"
        elif result.verdict == GONE and result.old.name in read[result.old.path]:
            yield f"새 자리에 없는데 부르는 곳이 있음: {result.old} — {read[result.old.path][result.old.name]}"


# 남길 글


def text_of(old: OldFile) -> str:
    """옛 파일에 남길 글."""
    if old.whole:
        package, _, name = dotted_of(old.whole).rpartition(".")
        return (f'"""몸은 {old.whole} 에 있다. 이 이름으로 불러도 그 모듈이 온다."""\n'
                f"import sys\n\nfrom {package} import {name}\n\nsys.modules[__name__] = {name}\n")
    sources = dict(old.borrowed)
    for name, place in old.homes.items():
        module = old.new.file(place.path)
        if module and place.name in module.units:
            sources[name] = Import(dotted_of(place.path), place.name)
    files = sorted({place.path for place in old.homes.values()})
    where = files[0] if len(files) == 1 else commonpath(files).replace("\\", "/")
    kept = [*(old.module.units["__all__"].nodes if "__all__" in old.module.units else []), *old.starter]
    blocks = ["\n" + "".join(old.module.lines[start - 1:end]) for start, end in map(old.module.span, kept)]
    return f'"""몸은 {where} 에 있다. 여기에는 옛 이름만 남긴다."""\n# ruff: noqa: F401\n' + "".join([*_import_lines(sources), *blocks])


def _import_lines(sources: dict[str, Import]) -> Iterator[str]:
    groups: dict[str, list[str]] = {}
    for name, source in sources.items():
        if source.name:
            groups.setdefault(source.module, []).append(source.name if source.name == name else f"{source.name} as {name}")
        else:
            yield f"import {source.loads}" + ("\n" if name == source.module else f" as {name}\n")
    for module, names in sorted(groups.items()):
        line = f"from {module} import {', '.join(sorted(names))}\n"
        yield line if len(line) <= LONGEST_LINE else f"from {module} import (\n" + "".join(f"    {name},\n" for name in sorted(names)) + ")\n"


def old_files(moved: MovedTables, tree: Tree) -> list[OldFile]:
    """표에 적힌 옛 파일."""
    homes: dict[str, dict[str, Place]] = {}
    for before, after in moved.table.moves.items():
        homes.setdefault(before.path, {})[before.name] = after
    asked = callers(tree, homes)
    thinned = {path: {place.path for place in names.values()} for path, names in homes.items()}
    return [OldFile(module, names, asked[path], tree, thinned) for path, names in homes.items() if (module := tree.file(path))]


def main(argv: list[str] | None = None, root: Path = ROOT) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("tables", type=Path, nargs="+")
    parser.add_argument("--write", action="store_true", help="옛 파일을 바꾼다")
    args = parser.parse_args(argv)
    tree = Tree(root)
    try:
        moved = read_tables(args.tables, tree)
    except TableError as err:
        print(err)
        return 1
    olds = old_files(moved, tree)
    wrong = [*unproven(moved, tree, {old.module.path: old.read for old in olds}), *(why for old in olds for why in reasons(old))]
    if wrong:
        print("이름만 남기지 못했습니다. 아무 파일도 고치지 않았습니다.\n" + "\n".join(f"  - {line}" for line in wrong))
        return 1
    for old in olds:
        text = text_of(old)
        print(f"{old.module.path}: {'통째로 가리킴' if old.whole else '다시 내보냄'}, {old.module.text.count(chr(10))}줄 → {text.count(chr(10))}줄")
        if args.write:
            ending = "\r\n" if "\r\n" in tree.raw(old.module.path) else "\n"
            (root / old.module.path).write_bytes(text.replace("\n", ending).encode("utf-8"))
        else:
            print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
