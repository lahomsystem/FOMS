"""옛 CSS 를 글자 그대로 새 구역 폴더로 옮긴다. 파일 통째로도, 줄 범위나 규칙만 골라서도 옮긴다.

    python -X utf8 tools/qa/move_css.py <옮길 표.json>              # 무엇을 만들지, 어떤 규칙이 빠졌고 남는지만 본다(--show 로 만들 글과 전체 목록까지)
    python -X utf8 tools/qa/move_css.py <옮길 표.json> --write      # 만든다. 이미 있는 파일은 덮지 않는다(덮으려면 --force)

표(파이썬 · 템플릿 · 스크립트와 같은 표에 함께 적어도 된다):
    {"moves": {"frontend/board/css/page.css": {"about": "현황판의 틀.", "from": [
                  "static/css/board.css",                      # 파일 통째
                  "static/css/common.css:120-300",             # 120~300번째 줄에 든 규칙. 규칙 한가운데는 자르지 못한다
                  "static/css/common.css:@412",                # 412번째 줄에서 시작하는 규칙
                  "static/css/common.css:.bd-row .bd-cell",    # 선택자가 똑같은 규칙. @media 안에 있는 것까지 모두
                  "static/css/common.css:.bd-tab*"]}},         # * 자리에는 아무 글자나 와도 된다
     "leave": ["static/css/board.css:.bd-old*"],               # 통째로 옮기면서 두고 올 규칙. 적는 법은 from 과 같다
     "loads": {"old": ["static/css/board.css", "static/css/common.css"],   # 옛 화면이 싣는 차례(안 적으면 표에 나온 차례)
               "new": ["frontend/board/main.css"]},                        # 새 화면이 싣는 차례(안 적으면 구역의 main.css)
     "screens": ["templates/board/*.html", "frontend/board/**/*.ts"]}      # 새 화면(안 적으면 구역 이름의 폴더와 표의 새 파일)

적은 차례대로 이어 붙이고, 규칙 앞에 붙은 주석은 따라간다. 상대 길로 적은 url() 은 새 폴더에 맞춘다. 500줄이 넘으면 규칙 경계에서
page-1.css · page-2.css 로 가르고 page.css 에는 그 둘을 싣는 줄만 남긴다. 다 옮긴 뒤에는 same_css.py 로 같은지 본다.
종료 코드: 0 옮길 수 있음(또는 옮김) · 1 표가 틀렸거나 풀 것이 남아 만들지 않음.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from tools.qa.code_tree import Tree  # noqa: E402
from tools.qa.css_judge import StyleJudge, load  # noqa: E402
from tools.qa.css_names import Sorted, others_using, read_names, rule_names, screen_files, sort_rules  # noqa: E402
from tools.qa.css_rules import Sheet  # noqa: E402
from tools.qa.css_table import NewSheet, StyleTable, read_styles  # noqa: E402
from tools.qa.css_write import file_of, relative_urls, write_sheet  # noqa: E402
from tools.qa.move_table import TableError  # noqa: E402
from tools.qa.template_judge import DECLARED, REORDERED, SAME  # noqa: E402

SHORT = 15


class Drafts(Tree):
    """아직 쓰지 않은 새 파일을 얹은 저장소."""

    def __init__(self, base: Tree, files: dict[str, str]) -> None:
        super().__init__(base.root)
        self.files = files

    def has(self, path: str) -> bool:
        return path in self.files or super().has(path)

    def raw(self, path: str) -> str:
        return self.files[path] if path in self.files else super().raw(path)


@dataclass
class NewStyle:
    """만들 CSS 하나. 500줄이 넘어 갈랐으면 ``files`` 가 여럿이다."""

    sheet: NewSheet
    files: dict[str, str]
    wrong: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


class Mover:
    """표 한 벌을 옮긴다."""

    def __init__(self, table: StyleTable, tree: Tree) -> None:
        self.table, self.tree = table, tree
        self.notes: list[str] = []

    def build(self) -> list[NewStyle]:
        """만들 글과, 옛것과 견준 결과."""
        styles = [NewStyle(sheet, files, notes=notes) for sheet in self.table.sheets for files, notes in [write_sheet(sheet)]]
        files: dict[str, str] = {}
        for style in styles:
            style.wrong += [f"새 파일의 이름이 겹침: {path}" for path in style.files if path in files]
            files.update(style.files)
            style.notes += self._lost_urls(style.sheet)
        judge = StyleJudge(self.table, self.tree, Drafts(self.tree, files))
        by_path = {style.sheet.path: style for style in styles}
        for result in judge.results():
            style = by_path.get(result.new)
            if result.verdict == REORDERED and style:
                style.notes += result.why
            elif result.verdict not in (SAME, DECLARED):
                (style or styles[0]).wrong += [f"옛것과 다름: {result.old} → {result.new}", *result.why]
        self.notes += [note for note in judge.notes if not note.startswith("새 화면이 싣지 않는")]
        return styles

    def _lost_urls(self, sheet: NewSheet) -> Iterator[str]:
        for pick in sheet.picks:
            for rule in pick.rules:
                for url in relative_urls(pick.sheet.text[rule.at:rule.end]):
                    if not self.tree.has(file_of(url, pick.sheet.path)):
                        yield f"url() 이 가리키는 파일이 없음: {url} ({pick.sheet.path}:{pick.sheet.line(rule.at)})"

    def imports(self) -> list[str]:
        """구역의 main.css 에 아직 없는 줄."""
        lines = []
        for sheet in self.table.sheets:
            home = "/".join(sheet.path.split("/")[:2])
            if home.startswith("frontend/") and sheet.path not in load(self.tree, [f"{home}/main.css"]).paths:
                lines.append(f"{home}/main.css  @import './{sheet.path.removeprefix(home + '/')}';")
        return lines

    def sort(self, table: Path) -> tuple[list[str], Sorted]:
        """(새 화면의 파일, 쓰임새로 가른 규칙)"""
        moves = json.loads(table.read_text(encoding="utf-8"))["moves"]
        screens = screen_files(self.table, self.tree, moves)
        if not screens:
            return [], Sorted()
        shared = set(load(self.tree, self.table.new_loads).paths)
        extra = [Sheet(path, self.tree.raw(path)) for path in self.table.old_loads if path not in self.table.olds and path not in shared]
        sheets = [*self.table.olds.values(), *extra]
        moved = {rule for sheet in self.table.sheets for pick in sheet.picks for rule in pick.rules}
        wanted = {name for sheet in sheets for rule in sheet.rules() for name in rule_names(rule)}
        gone = {str(line).strip().removesuffix(":*") for part in moves.values() for line in part["from"]}
        return screens, sort_rules(sheets, moved, read_names(self.tree, screens), others_using(self.tree.root, wanted, {*screens, *gone}))


def report(styles: list[NewStyle], show: bool) -> Iterator[str]:
    """만들 파일마다 무엇이 들어가고 무엇이 막혔는지."""
    for style in styles:
        picked = sum(len(pick.rules) for pick in style.sheet.picks)
        yield f"{style.sheet.path}  규칙 {picked}개 ← {', '.join(pick.line for pick in style.sheet.picks)}"
        if len(style.files) > 1:
            yield "  500줄이 넘어 가름: " + " · ".join(f"{path.rpartition('/')[2]} {text.count(chr(10))}줄" for path, text in list(style.files.items())[1:])
        yield from (f"  풀어야 함: {line}" for line in style.wrong)
        yield from _some([f"  눈으로 볼 것: {line}" for line in style.notes], show)
        if show:
            yield from (f"\n── {path}\n{text}" for path, text in style.files.items())


def _some(lines: list[str], show: bool) -> Iterator[str]:
    yield from lines if show else lines[:SHORT]
    if len(lines) > SHORT and not show:
        yield f"    … {len(lines) - SHORT}개 더 있음(--show 로 모두 보기)"


def names_report(screens: list[str], found: Sorted, show: bool) -> Iterator[str]:
    """새 화면이 쓰는 이름으로 가른 규칙."""
    if not screens:
        yield "\n새 화면의 템플릿과 스크립트가 아직 없어, 필요한 규칙과 안 쓰는 규칙은 가리지 못했습니다(다른 곳에 있으면 표의 screens 에 적을 것)"
        return
    yield f"\n새 화면 파일 {len(screens)}개가 쓰는 이름으로 가른 규칙"
    for title, rows in (("새 화면이 쓰는데 표에 없는 규칙. from 에 적을 것", found.missing),
                        ("옮기지만 새 화면은 안 쓰고 다른 화면이 쓰는 규칙", found.elsewhere),
                        ("옮기지만 아무도 안 쓰는 규칙. leave 에 적으면 두고 옴", found.nobody),
                        ("이름을 이어 붙여 쓰는 것 같아 남긴 규칙. 정말 쓰는지 볼 것", found.guessed)):
        if rows:
            yield f"  {title} ({len(rows)}개)"
            yield from _some([f"    {row}" for row in rows], show)


def main(argv: list[str] | None = None, root: Path = ROOT) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("table", type=Path)
    parser.add_argument("--write", action="store_true", help="파일을 만든다")
    parser.add_argument("--force", action="store_true", help="이미 있는 새 파일도 덮는다")
    parser.add_argument("--show", action="store_true", help="만들 글과 목록을 모두 본다")
    args = parser.parse_args(argv)
    tree = Tree(root)
    try:
        mover = Mover(read_styles(args.table, tree), tree)
        styles = mover.build()
    except TableError as err:
        print(err)
        return 1
    print("\n".join(report(styles, args.show)))
    print("\n".join(names_report(*mover.sort(args.table), args.show)))
    for note in mover.notes:
        print(f"눈으로 볼 것: {note}")
    if any(style.wrong for style in styles):
        print("\n만들지 않았습니다. 먼저 풀 것")
        return 1
    if lines := mover.imports():
        print("\nmain.css 에 넣을 줄(옛 화면이 싣던 차례대로)\n" + "\n".join(f"  {line}" for line in lines))
    return write({path: text for style in styles for path, text in style.files.items()}, root, args.force) if args.write else 0


def write(files: dict[str, str], root: Path, force: bool) -> int:
    """파일로 쓴다. 하나라도 이미 있으면 아무것도 쓰지 않는다."""
    there = [path for path in files if (root / path).exists()]
    if there and not force:
        print("\n이미 있는 파일이라 덮지 않음: " + ", ".join(there))
        return 1
    for path, text in files.items():
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_bytes(text.encode("utf-8"))
    print("\n만든 파일: " + ", ".join(files))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
