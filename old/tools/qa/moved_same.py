"""옮길 표마다 옛 코드와 새 코드를 견주고, 달라진 것마다 까닭과 시험이 적혀 있는지 본다.

    python -X utf8 tools/qa/moved_same.py <구역 폴더> [<구역 폴더> …] --kind py|ts|html|css [--tables <옮길 표 폴더>]

견주는 일은 same_code.py(py) · same_script.mjs(ts) · same_template.py(html) · same_css.py(css)가 한다. 여기서는 그 구역의 새 파일이 적힌 표를 찾아 하나씩 견주게 한다.
``--tables`` 를 안 적으면 ``tools/qa/moves/`` 의 폴더를 모두 뒤진다. foms/core 와 frontend/shell 의 표는 구역 이름을 ``core`` 로 적는다.

사람이 새로 쓴 함수는 표 옆의 ``<표 이름>.by_hand.json`` 에 까닭과, 옛것과 같은 답을 내는지 보는 시험을 적는다.
    {"옛 이름": {"why": "세 겹 if 를 표로 바꿨다", "test": "tests/domains/test_history.py::test_same_rows"}}
옛 이름은 표에 적은 대로 쓴다. 같은 이름이 여럿이면 ``파일:이름`` 이나 ``이름@줄`` 로 적는다.
템플릿과 CSS 는 결과 글의 화살표 왼쪽을 그대로 적는다(``templates/x.html:120-180`` · ``static/css/x.css:.bd-tab*``).

까닭이 있어야 하는 것: '다름' · '없어짐' · 몸은 같아도 부르는 것이 달라진 것. 그 까닭이 표의 다른 줄에 있으면 그 줄에만 적으면 된다.
템플릿과 CSS 는 까닭이 있어 넘어간 것도 '한 번 볼 것' 으로 알린다. 새 CSS 가 깨졌거나 없으면 까닭을 적어도 실패다.
새 파일이 하나도 없는 표와, 줄이 모두 더 작은 표들에 있는 합본은 견주지 않는다.

종료 코드: 0 모두 같거나 까닭이 있음 · 1 까닭이 모자라거나 표가 틀림 · 2 쓰는 법이 틀림.
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import re
import subprocess
import sys
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from tools.qa import same_code, same_css, same_template  # noqa: E402
from tools.qa.code_tree import Tree  # noqa: E402
from tools.qa.move_table import TableError, read_table  # noqa: E402

MOVES = "tools/qa/moves"
BY_HAND = ".by_hand.json"
#: area_gate.py 가 로그에서 골라 표 아래에 다시 보여 주는 줄.
NOTE = "[알림] "
SUFFIXES = {"py": (".py",), "ts": (".ts", ".tsx"), "html": (".html",), "css": (".css",)}
SHEETS = {"html": same_template.main, "css": same_css.main}
SAME_SCRIPT = Path(__file__).with_name("same_script.mjs")
SCRIPT_PAIR = re.compile(r"  \[(?P<verdict>[^\]]+)\] (?P<path>\S+):(?P<line>\d+) (?P<name>.+) → (?P<new>\S+):\d+ .+")
SCRIPT_GONE = re.compile(r"  \[없어짐\] (?P<path>\S+?):(?P<name>.+) → (?P<new>\S+) 에 .+")
SHEET_PAIR = re.compile(r"\[(?P<verdict>[^\]]+)\] (?P<old>.+) → (?P<new>\S+|\(.+\))")
SHEET_BROKEN = re.compile(rf"\[(?:{same_code.DIFFERENT}|{same_code.GONE})\] (?!.* → ).+")
#: 화면이 달라질 수도 있어 사람이 한 번 볼 판정.
LOOK_AGAIN = ("차례만 다름", "빈칸만 다름")
UNPROVEN_CALL = "(같은 일을 하는지 직접 본다)"


@dataclass(frozen=True)
class MoveTable:
    """옮길 표 하나에서 이 구역 · 이 갈래의 것만 본 것. ``lines`` 는 (새 파일, 표의 한 줄)."""

    path: Path
    lines: frozenset[tuple[str, str]]

    def is_started(self, root: Path) -> bool:
        return any((root / new).is_file() for new, _ in self.lines)


@dataclass(frozen=True)
class Judged:
    """표의 짝 하나와 그 판정. 템플릿과 CSS 는 ``path`` 를 비우고 표에 적은 옛 자리를 통째로 ``name`` 에 둔다."""

    path: str
    name: str
    line: str
    new: str
    verdict: str
    needs_why: bool

    def __str__(self) -> str:
        return f"[{self.verdict}] {self.path}{':' if self.path else ''}{self.name} → {self.new}"

    def is_called(self, key: str) -> bool:
        """``이름`` · ``파일:이름`` · ``이름@줄`` · ``@줄`` 가운데 무엇으로 적어도 알아본다."""
        if not self.path:
            return key == self.name
        path, _, name = key.rpartition(":")
        plain, _, line = name.partition("@")
        return path in ("", self.path) and (name == self.name or (plain in ("", self.name) and line == self.line != ""))


# 표 고르기


def folders_of(area: str) -> tuple[str, ...]:
    """구역의 새 코드가 있는 자리."""
    return ("foms/core/", "frontend/shell/") if area == "core" else (f"foms/areas/{area}/", f"frontend/{area}/", f"templates/{area}/")


def tables_of(areas: list[str], kind: str, root: Path, folder: Path | None = None) -> list[MoveTable]:
    """이 구역의 새 파일이 적힌 표.

    Raises:
        TableError: 읽을 수 없는 표가 있다.
    """
    places = tuple(place for area in areas for place in folders_of(area))
    paths = folder.glob("*.json") if folder else (root / MOVES).glob("*/*.json")
    found = [MoveTable(path, _lines(path, places, SUFFIXES[kind])) for path in sorted(paths) if not path.name.endswith(BY_HAND)]
    return [table for table in found if table.lines]


def _lines(path: Path, places: tuple[str, ...], suffixes: tuple[str, ...]) -> frozenset[tuple[str, str]]:
    try:
        moves = json.loads(path.read_text(encoding="utf-8")).get("moves", {})
        return frozenset((new, line) for new, part in moves.items() if new.startswith(places) and new.endswith(suffixes) for line in part["from"])
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as err:
        raise TableError(f"표를 읽지 못했습니다: {path}: {err!r}") from err


def without_unions(tables: list[MoveTable]) -> list[MoveTable]:
    """줄이 모두 더 작은 표들에 있는 합본을 뺀다. 같은 함수의 까닭을 두 곳에 적지 않게 한다.

    작은 표가 하나뿐이면 합본과 줄 수가 같다. 그때는 이름의 차례로 가른다. 윈도우의 Path 는 대문자와 소문자를 한 글자로 보아
    리눅스와 차례가 다르므로 글자로 견준다.
    """
    known: set[tuple[str, str]] = set()
    chosen = []
    for table in sorted(tables, key=lambda one: (len(one.lines), one.path.as_posix())):
        if not table.lines <= known:
            chosen.append(table)
            known |= table.lines
    return sorted(chosen, key=lambda one: one.path)


# 견주기


def judge_python(table: Path, root: Path) -> list[Judged]:
    """파이썬 표 하나를 견준다. 같은 내용을 same_code.py 의 꼴 그대로 찍는다."""
    tree = Tree(root)
    moves = read_table(table, tree)
    same_code.main([str(table)], root)
    judge = same_code.Judge(moves, tree, tree)
    return [Judged(result.old.path, result.old.name, "", result.new.path, result.verdict, _needs_why(judge, (result.old, result.new)))
            for result in judge.results() if result.old]


def _needs_why(judge: same_code.Judge, pair: same_code.Pair) -> bool:
    """이 짝에 까닭을 적어야 하는가. 달라진 까닭이 표의 다른 줄에 있으면 그 줄에 적는다."""
    known, seen, waiting = {*judge.table.moves.items()}, {pair}, [pair]
    while waiting:
        one = waiting.pop()
        if judge.facts[one].kind in (same_code.DIFFERENT, same_code.GONE):
            return True
        for blocker in judge.unproven(one).values():
            if blocker is None:
                return True
            if blocker not in known | seen:
                seen.add(blocker)
                waiting.append(blocker)
    return False


def judge_script(table: Path, root: Path) -> list[Judged]:
    """화면 스크립트 표 하나를 견준다.

    Raises:
        TableError: 표가 틀려 견주지 못했다.
    """
    done = subprocess.run(["node", str(SAME_SCRIPT), str(table), "--show"], cwd=root, capture_output=True, text=True, encoding="utf-8", check=False)
    print(done.stdout + done.stderr)
    judged = read_script_report(done.stdout)
    if done.returncode and not any(one.verdict == same_code.GONE for one in judged):
        raise TableError(done.stderr.strip() or f"same_script.mjs 가 {done.returncode} 로 끝났습니다")
    return judged


def read_script_report(text: str) -> list[Judged]:
    """same_script.mjs --show 가 적은 글에서 짝마다의 판정을 읽는다."""
    found: list[Judged] = []
    for line in text.splitlines():
        if gone := SCRIPT_GONE.fullmatch(line):
            found.append(Judged(gone["path"], gone["name"], "", gone["new"], same_code.GONE, needs_why=True))
        elif pair := SCRIPT_PAIR.fullmatch(line):
            found.append(Judged(pair["path"], pair["name"], pair["line"], pair["new"], pair["verdict"], pair["verdict"] == same_code.DIFFERENT))
        elif line.endswith(UNPROVEN_CALL) and found:
            last = found.pop()
            found.append(Judged(last.path, last.name, last.line, last.new, last.verdict, needs_why=True))
    return found


def judge_sheet(table: Path, root: Path, kind: str) -> list[Judged]:
    """템플릿이나 CSS 표 하나를 견준다. 견주는 도구는 다른 것이 있어도 0 으로 끝나서 적은 글을 읽는다.

    Raises:
        TableError: 표가 틀려 견주지 못했거나, 새 파일이 깨졌거나 없다.
    """
    said = io.StringIO()
    with contextlib.redirect_stdout(said):
        failed = SHEETS[kind]([str(table), "--show"], root)
    if failed:
        raise TableError(said.getvalue().strip())
    print(said.getvalue())
    lines = said.getvalue().splitlines()
    if broken := [line for line in lines if SHEET_BROKEN.fullmatch(line)]:
        raise TableError(f"새 파일을 읽지 못했습니다: {' · '.join(broken)}")
    pairs = [pair for line in lines if (pair := SHEET_PAIR.fullmatch(line))]
    return [Judged("", pair["old"], "", pair["new"], pair["verdict"], pair["verdict"] in (same_code.DIFFERENT, same_code.GONE)) for pair in pairs]


def judge(table: Path, root: Path, kind: str) -> list[Judged]:
    """표에서 이 갈래의 줄을 견준다."""
    if kind in SHEETS:
        return judge_sheet(table, root, kind)
    return (judge_python if kind == "py" else judge_script)(table, root)


# 까닭


def read_reasons(table: Path) -> dict[str, dict[str, str]]:
    """표 옆에 적어 둔 까닭. 적은 것이 없으면 빈 묶음.

    Raises:
        TableError: 파일을 읽을 수 없거나 꼴이 다르다.
    """
    where = table.with_name(table.stem + BY_HAND)
    if not where.is_file():
        return {}
    try:
        reasons = json.loads(where.read_text(encoding="utf-8"))
        return {key: {"why": str(said.get("why") or "").strip(), "test": str(said.get("test") or "").strip()} for key, said in reasons.items()}
    except (OSError, ValueError, AttributeError) as err:
        raise TableError(f"까닭을 적은 파일을 읽지 못했습니다: {where.name}: {err!r}") from err


def weak_point(reason: dict[str, str], root: Path) -> str:
    """까닭에서 모자란 것. 없으면 빈 글."""
    if not reason["why"]:
        return "까닭(why)이 비어 있습니다"
    path, *names = reason["test"].split("::")
    if not path.startswith("tests/") or not (root / path).is_file():
        return f"적은 시험 파일이 없습니다: {path or '(빈칸)'}"
    text = (root / path).read_text(encoding="utf-8")
    missing = [name for name in names if name.partition("[")[0] not in text]
    return f"{path} 에 그 시험이 없습니다: {missing[0]}" if missing else ""


def in_areas(judged: list[Judged], areas: list[str]) -> list[Judged]:
    """이 구역의 것. 옛 템플릿에 남은 둘레는 새 파일 자리에 '(…)' 로 적혀 나오니 그것도 넣는다."""
    places = tuple(place for area in areas for place in folders_of(area))
    return [one for one in judged if one.new.startswith((*places, "("))]


def reason_of(one: Judged, reasons: dict[str, dict[str, str]]) -> dict[str, str] | None:
    return next((reason for key, reason in reasons.items() if one.is_called(key)), None)


def lacking(judged: list[Judged], reasons: dict[str, dict[str, str]], areas: list[str], root: Path) -> Iterator[str]:
    """까닭이 모자란 것마다 한 줄."""
    for key in reasons:
        names = [one for one in judged if one.is_called(key)]
        if len(names) > 1:
            yield f"'{key}' 라는 이름이 {len(names)}개입니다. '파일:이름' 이나 '이름@줄' 로 적으십시오"
    for one in in_areas(judged, areas):
        if one.needs_why:
            said = reason_of(one, reasons)
            if weak := weak_point(said, root) if said else "까닭이 없습니다":
                yield f"{one}: {weak}"


def leftovers(judged: list[Judged], reasons: dict[str, dict[str, str]]) -> Iterator[str]:
    """이제 필요 없는 까닭마다 한 줄."""
    for key in reasons:
        names = [one for one in judged if one.is_called(key)]
        if not any(one.needs_why for one in names):
            yield f"'{key}' 는 이미 '{names[0].verdict}' 입니다" if names else f"'{key}' 는 표에 없는 이름입니다"


def worth_a_look(judged: list[Judged], reasons: dict[str, dict[str, str]], areas: list[str], root: Path) -> Iterator[str]:
    """넘어가지만 화면이 달라질 수 있는 템플릿과 CSS 마다 한 줄."""
    for one in in_areas(judged, areas):
        said = reason_of(one, reasons) if one.needs_why else None
        if one.verdict in LOOK_AGAIN:
            yield str(one)
        elif said and not weak_point(said, root):
            yield f"{one}: {said['why']}"


def look(table: MoveTable, kind: str, areas: list[str], root: Path) -> list[str]:
    """표 하나를 견주고, 모자란 것을 준다."""
    print(f"== {table.path.parent.name}/{table.path.name}", flush=True)
    try:
        reasons = read_reasons(table.path)
        judged = judge(table.path.resolve(), root, kind)
    except TableError as err:
        return [f"{table.path.name}: {err}"]
    if kind in SHEETS:
        for line in worth_a_look(judged, reasons, areas, root):
            print(f"{NOTE}한 번 볼 것: {line}")
    for line in leftovers(judged, reasons):
        print(f"{NOTE}{table.path.stem}{BY_HAND} 에서 지울 것: {line}")
    return [f"{table.path.name}: {line}" for line in lacking(judged, reasons, areas, root)]


def main(argv: list[str] | None = None, root: Path = ROOT) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("areas", nargs="+", metavar="구역")
    parser.add_argument("--kind", required=True, choices=SUFFIXES)
    parser.add_argument("--tables", type=Path, metavar="폴더", help="이 폴더의 표만 본다")
    args = parser.parse_args(argv)
    try:
        tables = without_unions(tables_of(args.areas, args.kind, root, args.tables))
    except TableError as err:
        print(err)
        return 1
    chosen = [table for table in tables if table.is_started(root)]
    for table in tables:
        if table not in chosen:
            print(f"{NOTE}새 파일이 아직 없어 견주지 않은 표: {table.path.name}")
    if not chosen:
        print(f"{NOTE}견줄 {args.kind} 표가 없습니다: {' · '.join(args.areas)}")
    wrong = [line for table in chosen for line in look(table, args.kind, args.areas, root)]
    print("\n".join(["", *(f"[모자람] {line}" for line in wrong), f"표 {len(chosen)}개를 견줌 · 모자란 것 {len(wrong)}개"]))
    return int(bool(wrong))


if __name__ == "__main__":
    raise SystemExit(main())
