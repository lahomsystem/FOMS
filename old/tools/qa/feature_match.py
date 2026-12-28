"""기능 목록의 '새 위치'와 '확인' 칸을 새 코드에서 찾아 채우고, 빈칸이 남은 줄을 보여 준다.

    python -X utf8 -W ignore tools/qa/feature_match.py <구역 폴더 이름> [구역 폴더 이름 …] [--list 목록 이름] [--seen 폴더] [--write]

목록은 `docs/plans/areas/<구역>.md` 이고, 목록 하나를 여러 구역이 나누어 쓰면 폴더를 모두 적고 `--list admin-records` 처럼 적는다.
`--seen` 은 `feature_seen.py` 가 남긴 폴더다. 주지 않으면 '확인' 칸은 새로 채우지 않는다.
`--write` 를 주면 찾은 것을 목록에 적는다. 이미 적힌 칸은 고치지 않는다.
적힌 '새 위치'에 그 기능이 정말 있는지도 다시 보고, 없으면 '적힌 자리에 없음'으로 보여 준다.
손으로 적을 때는 `파일 (그 파일에 있는 이름)` 처럼 적는다. 옮기지 않은 것은 `없앰: 까닭`, `뺌: 무엇` 으로 적고, 그 줄의 '확인'도 손으로 적는다.
종료 코드: 0 모두 채워짐 · 1 빈칸이나 어긋난 자리가 있음 · 2 구역이나 목록이 없음.
"""
from __future__ import annotations

import argparse
import re
import sys
from collections import Counter
from dataclasses import dataclass, field, replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from tools.qa.feature_marks import MOST, Sight, has_mark, holds, places, proofs, wanted  # noqa: E402 — 저장소 자리를 먼저 넣어야 불린다
from tools.qa.feature_server import KEPT, Server, borrowed  # noqa: E402 — 저장소 자리를 먼저 넣어야 불린다

ROOT = Path(__file__).resolve().parents[2]
WRITTEN_FILE = re.compile(r"(?<![\w/])((?:foms|frontend|templates|static)/[\w./-]+\.(?:py|ts|html|css|js))(?: \(([^)]*)\))?")
NAME_IN_FILE = re.compile(r"[A-Za-z_][\w-]{2,}")
KIND_WORDS = {"class", "data", "name", "href"}
NOT_MOVED = ("없앰: ", "뺌: ")


@dataclass(frozen=True)
class Line:
    """목록의 한 줄. `at` 은 파일에서 몇째 줄인지."""

    at: int
    kind: str
    name: str
    old: str
    detail: str
    new: str
    checked: str

    def text(self) -> str:
        return f"| {self.name} | {self.old} | {self.detail} | {self.new} | {self.checked} |"


def read(path: Path) -> list[Line]:
    lines, kind = [], ""
    for at, text in enumerate(path.read_text(encoding="utf-8").splitlines()):
        if text.startswith("## "):
            kind = text[3:].rpartition(" (")[0]
        elif text.startswith("| ") and not text.startswith("| 이름 |"):
            lines.append(Line(at, kind, *(cell.strip() for cell in text.strip("|").split(" | "))))
    return lines


def write(path: Path, lines: list[Line]) -> None:
    texts = path.read_text(encoding="utf-8").splitlines()
    for line in lines:
        texts[line.at] = line.text()
    path.write_text("\n".join(texts) + "\n", encoding="utf-8", newline="\n")


@dataclass
class Finder:
    """새 구역 코드에서 줄마다의 자리와 확인을 찾는다. 앱은 서버 줄이 있을 때만 불러온다."""

    root: Path
    folders: list[str]
    sights: list[Sight] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.server = Server(self.folders)
        files = [path for top in ("templates", "frontend") for folder in self.folders for path in (self.root / top / folder).rglob("*")]
        self.texts = {path.relative_to(self.root).as_posix(): path.read_text(encoding="utf-8") for path in sorted(files)
                      if path.suffix in (".html", ".ts")}

    def place(self, line: Line) -> str:
        if line.kind.startswith("빌려 쓰는"):
            return KEPT if borrowed(line.name) else ""
        if line.kind == "주소":
            return self.server.views.get(line.name, "")
        if line.kind == "DB 칸":
            found = sorted(self.server.column(line.name))
        else:
            found = places(self.texts, line.kind, line.name)
        return ", ".join(found[:MOST]) + (f" 등 {len(found)}곳" if len(found) > MOST else "")

    def proof(self, line: Line) -> str:
        if line.new.startswith(NOT_MOVED):
            return ""
        if line.kind.startswith("빌려 쓰는"):
            return "쓰는 쪽과 옛 자리가 그대로 이어져 있음" if borrowed(line.name) else ""
        if line.kind == "DB 칸" and self.sights:
            used = self.server.column(line.name)
            found = [one.label for one in self.sights if any(lines & one.lines.get(path, set()) for path, lines in used.items())]
        else:
            found = proofs(self.sights, line.kind, line.name) or self._renamed(line)
        return ", ".join(list(dict.fromkeys(found))[:MOST])

    def _renamed(self, line: Line) -> list[str]:
        """이름이 바뀐 줄은 '새 위치' 괄호 안에 적힌 새 표지가 나온 갈래를 찾는다."""
        inside = " ".join(names for _, names in WRITTEN_FILE.findall(line.new))
        marks = [name for name in NAME_IN_FILE.findall(inside) if "-" in name]
        return [one.label for one in self.sights if marks and all(one.has(mark) for mark in marks)]

    def fill(self, line: Line) -> Line:
        """빈칸만 채운다. 자리를 못 찾은 줄은 확인도 비워 둔다."""
        line = replace(line, new=line.new or self.place(line))
        return replace(line, checked=line.checked or (self.proof(line) if line.new else ""))

    def misplaced(self, line: Line) -> str:
        """적힌 '새 위치'가 틀렸으면 그 까닭."""
        if line.new.startswith((*NOT_MOVED, KEPT)):
            files = WRITTEN_FILE.findall(line.new.partition(": ")[2])
            return next((f"{path} 없음" for path, _ in files if not (self.root / path).is_file()), "")
        files = WRITTEN_FILE.findall(line.new)
        if not files:
            return "파일 이름이 없음"
        return next((why for path, inside in files if (why := self._not_there(line, path, inside))), "")

    def _not_there(self, line: Line, path: str, inside: str) -> str:
        if not (self.root / path).is_file():
            return f"{path} 없음"
        text = (self.root / path).read_text(encoding="utf-8-sig")
        if inside:
            names = [name for name in NAME_IN_FILE.findall(inside) if name not in KIND_WORDS]
            return next((f"{path} 에 {name} 없음" for name in names if not holds(text, name)), "")
        if line.kind == "DB 칸":
            return "" if holds(text, line.name.partition(".")[2]) else f"{path} 에 그 칸이 없음"
        if line.kind in ("JS 듣는 움직임", "JS 부르는 주소"):
            return "" if places({path: text}, line.kind, line.name) else f"{path} 에 {line.name.partition(' ')[2]} 없음"
        lost = [mark for mark in sorted(wanted(line.kind, line.name).marks()) if not has_mark(line.kind, path, text, mark)]
        return f"{path} 에 {lost[0]} 없음" if lost else ""


def problem(finder: Finder, line: Line) -> str:
    if not line.new:
        return "새 위치 빈칸"
    if why := finder.misplaced(line):
        return f"적힌 자리에 없음: {why}"
    return "" if line.checked else "확인 빈칸"


def report(finder: Finder, lines: list[Line]) -> int:
    """모자란 줄을 보여 주고 그 수를 돌려준다."""
    left = [(line, why) for line in lines if (why := problem(finder, line))]
    for line, why in left:
        print(f"{why}  {line.kind}  {line.name}  [{line.old}]")
    count = Counter(why.partition(":")[0] for _, why in left)
    print(f"모두 {len(lines)}줄 · 채워진 것 {len(lines) - len(left)}" + "".join(f" · {why} {n}" for why, n in count.items()))
    return len(left)


def main(argv: list[str] | None = None, root: Path = ROOT) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("areas", nargs="+")
    parser.add_argument("--list", dest="listed")
    parser.add_argument("--seen", type=Path)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args(argv)
    path = root / "docs/plans/areas" / f"{args.listed or args.areas[0]}.md"
    if not path.is_file() or not all((root / "foms/areas" / area).is_dir() for area in args.areas):
        print(f"구역 폴더나 기능 목록이 없습니다: {', '.join(args.areas)} · {path}")
        return 2
    sights = [Sight.read(one) for one in sorted(args.seen.rglob("*.json"))] if args.seen else []
    finder = Finder(root, args.areas, sights)
    lines = [finder.fill(line) for line in read(path)]
    if args.write:
        write(path, lines)
    return 1 if report(finder, lines) else 0


if __name__ == "__main__":
    raise SystemExit(main())
