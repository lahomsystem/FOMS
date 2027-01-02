"""장부에 적은 모습과 지금 모습을 견줘 어긋난 곳을 찾고, 어떻게 고칠지 적는다."""
from __future__ import annotations

import subprocess
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass

from tools.qa.areas import COMMON, area_of
from tools.qa.css_rules import Unreadable
from tools.qa.in_step_ledger import MOVES, NO_AREA, Ledger, Seen, SeenTable
from tools.qa.in_step_now import NoNode, Repo, TableFile, changed_scripts, look_at_file, look_at_table, moved_names, planned_scripts, working
from tools.qa.in_step_prints import WHOLE, left_names
from tools.qa.in_step_styles import missing_rules, shown, unlisted
from tools.qa.move_table import Place, TableError
from tools.qa.same_code import CALLS, DECLARED, NOTES, SAME

RUN = "python -X utf8 tools/qa/in_step.py"
#: 증명된 정도. 여기에 없는 판정은 사람이 새로 쓴 것이다.
GRADES = {SAME: 0, NOTES: 0, DECLARED: 0, "선언만 다름": 0, "화면 값만 다름": 0, CALLS: 1, "부르는 이름만 다름": 1}
REWRITTEN = 2
#: 어긋난 곳 하나에 보여 줄 CSS 규칙의 수.
SHOWN_RULES = 5
INSTALL = "이 컴퓨터에 node 를 깔고 `npm ci` 를 한 번 돌리십시오."


@dataclass(frozen=True)
class Gap:
    """어긋난 곳 하나.

    Attributes:
        name: 장부에서 부르는 이름. ``옛 → 새`` 짝이거나 파일이거나 표다.
        what: 무엇이 어긋났는지.
        todo: 할 일. 명령은 네 칸 들여 쓴다.
        only_ledger: 코드는 맞고 장부만 옛 모습인가.
    """

    name: str
    what: str
    todo: tuple[str, ...]
    only_ledger: bool = False


def _new_path(key: str) -> str:
    """짝의 새 파일."""
    return key.partition(" → ")[2].partition(":")[0]


def grade(pair: Seen) -> int:
    """증명된 정도. 0 이면 같고, 1 이면 부르는 것만 다르고, 2 면 새로 쓴 것이다."""
    return GRADES.get(pair.verdict, REWRITTEN)


class AreaLook:
    """구역 하나를 장부와 견준다."""

    def __init__(self, repo: Repo, folder: str, ledger: Ledger) -> None:
        self.repo, self.folder, self.ledger = repo, folder, ledger
        self.every = repo.tables(folder)
        self.tables = working(self.every)

    def gaps(self) -> list[Gap]:
        """어긋난 곳 모두."""
        try:
            found = [*self._lost_tables(), *self._lost_new_files(), *(gap for table in self.tables for gap in self._table(table)), *self._files(), *self._styles()]
            # 두 표에 함께 있는 함수는 한 번만 알린다.
            return list({(gap.name, gap.what): gap for gap in reversed(found)}.values())[::-1]
        except SyntaxError as err:
            return [Gap(str(err.filename), wrong_syntax(err), ("문법을 바로잡은 뒤 다시 돌리십시오.",))]

    # 안내에 넣을 글

    def _seen(self, *names: str) -> str:
        return "    " + " ".join([RUN, "seen", self.folder, *(f'"{name}"' for name in names)])

    def _copy(self, table: TableFile, name: str) -> str:
        return f'    {RUN} copy {self._where(table)} "{name}"'

    def _where(self, table: TableFile) -> str:
        return f"{MOVES}/{self.folder}/{table.path.name}"

    def _diff(self, path: str, text: str) -> list[str]:
        """바뀐 내용을 보는 명령. 장부에 적은 글이 깃에 남아 있을 때만 준다."""
        if not text or not self.repo.text_id(path):
            return []
        found = subprocess.run(["git", "-C", str(self.repo.root), "cat-file", "-e", text], capture_output=True, check=False)
        return [] if found.returncode else ["무엇이 바뀌었는지 보는 명령:", f"    git diff {text} {path}"]

    def _new_places(self) -> str:
        """새 코드가 있는 곳."""
        named = [f"foms/areas/{self.folder}", f"frontend/{self.folder}", f"templates/{self.folder}"]
        moved = sorted({new.rpartition("/")[0] for table in self.tables for new in table.moves})
        places = [place for place in named if (self.repo.root / place).exists()] or moved
        guide = f"docs/plans/areas/{self.folder}.md"
        where = f"새 코드는 {' · '.join(places) or 'foms/areas 와 frontend'} 에 있습니다."
        return f"{where} 옛 파일마다 어디로 갔는지는 {guide} 에 있습니다." if (self.repo.root / guide).is_file() else where

    # 표로 옮긴 것

    def _is_settled(self, table: TableFile) -> bool:
        """장부에 적은 뒤로 표도, 견줄 때 읽은 파일도 그대로이고, 새 파일이 더 생기지 않았는가."""
        before = self.ledger.tables.get(table.name)
        return bool(before) and before.text == self.repo.text_id(self._where(table)) and table.compared <= before.reads.keys() and all(
            self.repo.text_id(path) == text for path, text in before.reads.items())

    def _lost_tables(self) -> Iterator[Gap]:
        for name in sorted(self.ledger.tables.keys() - {table.name for table in self.every}):
            yield Gap(name, f"장부에는 있는데 옮길 표가 없습니다: {MOVES}/{self.folder}/{name}.json",
                      ("실수로 지웠으면 되살리고, 일부러 지웠으면 장부에서도 빼십시오.", self._seen()))

    def _lost_new_files(self) -> Iterator[Gap]:
        lost = {_new_path(key): name for name, table in self.ledger.tables.items() for key in table.pairs}
        for path, name in sorted(lost.items()):
            if any(path in table.waiting for table in self.every):
                yield Gap(path, f"새 파일이 없어졌습니다: {path}",
                          ("실수로 지웠으면 되살리십시오. 다른 파일로 옮겼으면 표의 새 파일도 고친 뒤 장부에 적으십시오.", self._seen(name)))

    def _table(self, table: TableFile) -> Iterator[Gap]:
        before = self.ledger.tables.get(table.name)
        if before is None:
            yield Gap(table.name, f"아직 장부에 적지 않은 표입니다: {self._where(table)}", ("새 코드가 옛 코드와 맞는지 확인한 뒤 장부에 적으십시오.", self._seen(table.name)))
        elif not self._is_settled(table):
            yield from self._changed_table(table, before)

    def _changed_table(self, table: TableFile, before: SeenTable) -> Iterator[Gap]:
        others = [other for other in self.every if other is not table]
        missing: list[Place] = []
        try:
            now = look_at_table(self.repo, table, others, missing, before)
        except TableError as err:
            yield Gap(table.name, f"옮길 표와 옛 코드가 맞지 않습니다: {self._where(table)}\n   {err}",
                      ("옛 이름을 바꾸었으면 표에도 새 이름을 적고, 지웠으면 새 코드에서도 지운 뒤 표에서 그 줄을 빼십시오.", self._seen()))
            return
        except NoNode:
            changed = " · ".join(changed_scripts(self.repo, table, before))
            yield Gap(table.name, f"화면 스크립트가 바뀌었는데, 여기에는 node 나 node_modules 가 없어 옛것과 새것이 같은지 확인하지 못했습니다: {changed}",
                      (INSTALL, "그런 다음 같은지 봅니다.", f"    {RUN}"))
            return
        found = [*self._lost(before, now, missing), *self._pairs(table, before, now), *self._rest(before, now)]
        yield from found
        fresh = sorted(table.compared - before.reads.keys())
        if not found and fresh:
            yield Gap(table.name, f"새 파일이 생겼는데 아직 장부에 없습니다: {' · '.join(fresh)}", ("견줘 보니 옛 코드와 같습니다. 장부에 적으십시오.", self._seen(table.name)), only_ledger=True)
        elif not found and changed_scripts(self.repo, table, before):
            yield Gap(table.name, f"화면 스크립트가 바뀌었고, 견줘 보니 옛것과 새것은 같습니다. 장부만 옛 모습입니다: {self._where(table)}",
                      ("GitHub 검사에는 node 가 없는 곳이 있어 장부로만 확인합니다. 장부를 다시 적어 함께 올리십시오.", self._seen(table.name)), only_ledger=True)

    def _lost(self, before: SeenTable, now: SeenTable, missing: list[Place]) -> Iterator[Gap]:
        """옛 코드에서 없어진 이름."""
        tree = self.repo.tree
        lost: dict[str, str] = {str(place): "" for place in missing}
        for key, pair in before.pairs.items():
            old, _, new = key.partition(" → ")
            if key in now.pairs or pair.beside or not new.partition(":")[0].endswith(".py"):
                continue
            path, _, name = new.partition(":")
            module, old_module = tree.file(path), tree.file(old.partition(":")[0])
            if module and name in module.units and not (old_module and old.partition(":")[2] in old_module.units):
                lost[old] = new
        for old, new in lost.items():
            yield Gap(old, f"옛 이름이 없어졌습니다: {old}" + (f"\n   새 코드에는 그대로 있습니다: {new}" if new else ""),
                      ("이름만 바꾼 것이면 표에도 새 이름을 적으십시오.",
                       "기능을 지운 것이면 새 코드에서도 지우고, 표에 그 줄이 있으면 빼십시오. 그런 다음 장부를 다시 적습니다.", self._seen()))

    def _pairs(self, table: TableFile, before: SeenTable, now: SeenTable) -> Iterator[Gap]:
        worse = {key for key, pair in now.pairs.items() if is_worse(before.pairs.get(key), pair)}
        for key, pair in now.pairs.items():
            was = compared(before.pairs.get(key), pair)
            if key in worse and grade(pair) == 1:
                fresh = {name: needed for name, needed in pair.calls.items() if not was or name not in was.calls}
                blamed = [name for name, needed in fresh.items() if needed not in worse]
                if blamed:
                    yield self._other_calls(table, key, was, blamed)
            elif key in worse:
                yield self._broken(table, before, key, was, pair)
            if was and was.dropped != pair.dropped:
                yield Gap(key, f"옮길 때 떼어 낸 데코레이터가 바뀌었습니다: {key}\n   전: {was.dropped or '없음'}\n   지금: {pair.dropped or '없음'}",
                          ("새 코드에서 같은 일을 하는 곳(주소 · 권한)도 같은 뜻으로 고치십시오. 그런 다음 장부에 적습니다.", self._seen(key)))

    def _other_calls(self, table: TableFile, key: str, was: Seen | None, names: list[str]) -> Gap:
        return Gap(key, f"옛것과 새것이 부르는 것이 달라졌습니다: {key}\n   {' · '.join(names)}", self._mend(table, key, was))

    def _mend(self, table: TableFile, key: str, was: Seen | None) -> tuple[str, ...]:
        if was is None:
            return ("새 코드가 옛 코드와 같은 일을 하는지 확인한 뒤 장부에 적으십시오.", self._seen(key))
        if was.beside:
            return ("새 코드도 같은 뜻으로 고친 뒤 장부에 적으십시오.", self._seen(key))
        return ("그대로 옮긴 코드입니다. 아래 명령이 옛 코드에서 다시 옮겨 줍니다.", self._copy(table, key),
                "새 코드를 일부러 다르게 고친 것이면, 옛 코드와 같은 일을 하는지 확인한 뒤 장부에 적으십시오.", self._seen(key))

    def _broken(self, table: TableFile, before: SeenTable, key: str, was: Seen | None, pair: Seen) -> Gap:
        old, _, new = key.partition(" → ")
        if was is None:
            todo = self._mend(table, key, was) if pair.beside else (
                "그대로 옮기려면 이 명령을 돌리십시오.", self._copy(table, key), "새로 쓰는 것이면 다 쓴 뒤 장부에 적으십시오.", self._seen(key))
            return Gap(key, f"새로 생긴 짝인데 옛것과 새것이 같지 않습니다({pair.verdict}): {key}", todo)
        if was.new and not pair.new:
            return self._gone(table, key, was)
        path = old.partition(":")[0].partition("#")[0]
        diff = self._diff(path, before.reads.get(path, "")) if was.old != pair.old else []
        if grade(was) == REWRITTEN:
            todo = f"새 코드 {new} 도 같은 뜻으로 고친 뒤 장부에 적으십시오." if pair.new else "새 코드에는 이 이름이 없습니다. 같은 일을 하는 새 코드가 있으면 함께 고친 뒤 장부에 적으십시오."
            return Gap(key, f"옛 코드가 바뀌었습니다: {old}", (*diff, todo, self._seen(key)))
        return Gap(key, f"{_side(was, pair)}: {key}", (*diff, *self._mend(table, key, was)))

    def _gone(self, table: TableFile, key: str, was: Seen) -> Gap:
        old, _, new = key.partition(" → ")
        todo = self._mend(table, key, was) if grade(was) < REWRITTEN else (
            "실수로 지웠으면 되살리십시오. 이름을 바꾸었으면 표에도 새 이름을 적은 뒤 장부에 적으십시오.", self._seen(table.name))
        return Gap(key, f"새 코드에서 없어졌습니다: {new}\n   옛 코드에는 있습니다: {old}", todo)

    def _rest(self, before: SeenTable, now: SeenTable) -> Iterator[Gap]:
        for path, text in now.rest.items():
            if before.rest.get(path) != text:
                yield Gap(path, f"옛 스크립트에서 표로 옮기지 않은 부분이 바뀌었습니다: {path}", self._by_hand(path, before.reads.get(path, "")))

    # 표로 옮긴 CSS

    def _styles(self) -> Iterator[Gap]:
        try:
            fresh = unlisted(missing_rules(self.repo, self.folder, self.ledger.area), self.ledger.styles)
        except Unreadable as err:
            yield Gap("CSS", f"CSS 를 읽지 못해 옛것과 새것을 견주지 못했습니다.\n   {err}", ("CSS 를 바로잡은 뒤 다시 돌리십시오.",))
            return
        for one in fresh:
            rules = "\n".join(f"   {line}" for line in shown(one, SHOWN_RULES))
            yield Gap(one.old, f"옛 CSS 에는 있는데 새 CSS 에는 없는 규칙이 {len(one.rules)}개 있습니다: {one.old}\n{rules}",
                      (f"빠뜨린 것이면 새 CSS 로 옮기십시오: {' · '.join(one.news)}", "일부러 뺀 것이면 장부에 적으십시오.", self._seen(one.old)))

    # 표로 옮기지 않은 파일

    def _by_hand(self, path: str, text: str) -> tuple[str, ...]:
        return (*self._diff(path, text), f"같은 일을 하는 새 코드도 같은 뜻으로 고치십시오. {self._new_places()}",
                "새 코드에는 고칠 것이 없으면 그대로 두어도 됩니다. 확인을 마치면 장부에 적습니다.", self._seen(path))

    def _files(self) -> Iterator[Gap]:
        known = self.ledger.files
        paths = self.repo.old_files(self.ledger.area, known)
        moved, scripts = moved_names(self.every), planned_scripts(self.every)
        for path in paths:
            names = moved.get(path, frozenset())
            if path not in known and path not in scripts:
                yield from self._new_file(path, names)
            elif path in known and path not in scripts:
                yield from self._known_file(path, names)
        for path in sorted(known.keys() - set(paths)):
            # 모두 표에 있던 파일이면 표를 볼 때 알린다.
            if known[path][1]:
                yield self._missing_file(path)

    def _new_file(self, path: str, names: frozenset[str]) -> Iterator[Gap]:
        if look_at_file(self.repo, path, names)[1]:
            yield Gap(path, f"장부에 없는 옛 파일이 있습니다. 이 구역에 새로 생겼습니다: {path}", self._by_hand(path, ""))

    def _known_file(self, path: str, names: frozenset[str]) -> Iterator[Gap]:
        text, meaning, *listed = self.ledger.files[path]
        dropped = [name for name in listed if name not in names and WHOLE not in names]
        if dropped:
            yield Gap(path, f"옮길 표에서 빠진 것이 있습니다: {path}\n   {' · '.join(dropped)}",
                      ("표에서 일부러 뺀 것이면, 새 코드가 옛 코드와 같은 일을 하는지 확인한 뒤 장부에 적으십시오.", self._seen(path)))
        elif text != self.repo.text_id(path) and look_at_file(self.repo, path, frozenset(listed))[1] != meaning:
            left = left_names(self.repo.tree, path, names)
            if meaning or not left:
                yield Gap(path, f"옛 파일이 바뀌었습니다: {path}", self._by_hand(path, text))
            else:
                yield Gap(path, f"모두 표에 있던 옛 파일에 표에 없는 것이 생겼습니다: {path}\n   {' · '.join(left)}",
                          ("그대로 옮길 것이면 표에 줄을 더하고, 새로 쓸 것이면 새 코드에 같은 기능을 만드십시오. 그런 다음 장부에 적습니다.", self._seen(path)))

    def _missing_file(self, path: str) -> Gap:
        if (self.repo.root / path).is_file():
            return Gap(path, f"옛 파일이 '{self.ledger.area}' 구역에서 빠졌습니다: {path}",
                       ("주인을 적는 표 tools/qa/area_owners.tsv 가 바뀌었는지 보십시오. 맞게 바꾼 것이면 장부를 다시 적습니다.", self._seen()))
        return Gap(path, f"옛 파일이 없어졌습니다: {path}",
                   (f"새 코드에서도 같은 기능을 지우거나, 옮겨 간 파일에 맞추십시오. {self._new_places()}", "그런 다음 장부를 다시 적습니다.", self._seen(path)))


def wrong_syntax(err: SyntaxError) -> str:
    return f"파이썬 문법이 틀려 읽지 못했습니다: {err.filename} {err.lineno}번째 줄"


def unopened(repo: Repo, folder: str) -> list[Gap]:
    """장부가 없는 폴더에 이미 옮긴 표가 있으면 장부를 만들라고 알린다."""
    tables = working(repo.tables(folder))
    if not tables:
        return []
    fresh = [new for table in tables for new in table.moves]
    olds = Counter(area_of(old, repo.root) for table in tables for old in table.sources("").values())
    area = NO_AREA if not olds or all(new.startswith(COMMON) for new in fresh) else olds.most_common(1)[0][0]
    names = " · ".join(table.path.name for table in tables)
    return [Gap(folder, f"새 코드는 만들었는데 아직 장부가 없습니다: {MOVES}/{folder} ({names})",
                ("새 코드가 옛 코드와 맞는지 확인한 뒤 장부를 만드십시오.", f'    {RUN} seen {folder} --area "{area}"'))]


def compared(was: Seen | None, now: Seen) -> Seen | None:
    """``now`` 와 견줄 장부의 짝. 장부에 적을 때 새 코드에 없던 이름이 생겼으면 처음 보는 짝으로 친다."""
    return None if was and now.new and not was.new else was


def is_worse(was: Seen | None, now: Seen) -> bool:
    """장부에 적은 것보다 덜 증명되는가."""
    was = compared(was, now)
    if was is None:
        return grade(now) > 0
    if grade(was) == REWRITTEN:
        return grade(now) > 0 and (was.old != now.old or was.new != now.new == "")
    return grade(now) > grade(was) or bool(now.calls.keys() - was.calls.keys())


def _side(was: Seen, now: Seen) -> str:
    """어느 쪽이 바뀌었는지."""
    if was.old != now.old and was.new != now.new:
        return "옛 코드와 새 코드가 서로 다르게 바뀌었습니다"
    return "옛 코드가 바뀌었습니다" if was.old != now.old else "새 코드가 바뀌었습니다"
