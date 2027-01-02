"""옛 코드가 바뀌면 새 코드도 함께 고쳤는지 본다. 같은 일을 하는 코드가 두 벌 있는 동안, 한쪽만 고쳐 서로 달라지는 것을 막는다.

    python -X utf8 tools/qa/in_step.py                          모든 구역을 본다
    python -X utf8 tools/qa/in_step.py seen <구역이나 표> [이름 …]  새 코드를 맞춘 뒤, 지금의 옛 코드를 확인한 것으로 장부에 적는다
    python -X utf8 tools/qa/in_step.py copy <표> [이름 …]         그대로 옮긴 함수를 옛 코드에서 다시 옮긴다

구역마다 ``tools/qa/moves/<구역 폴더>/`` 에 옮길 표(move_code.py 와 move_script.mjs 의 표)와 장부 ``seen.json`` 이 있다. 폴더 이름은 새 코드의 폴더와 달라도 된다.
장부를 처음 만들 때는 areas.py 의 구역 이름을 함께 적는다: ``in_step.py seen settlement --area 정산``
구역이 아닌 폴더(foms/core · frontend/shell 로 옮기는 표)는 ``--area 없음`` 으로 적는다. 그러면 표에 적힌 것만 본다.

새 파일이 아직 없는 표와, 새 화면 스크립트끼리 옮긴 표는 넘어간다. 새 파일이 일부만 있으면 있는 것만 본다. 새 파일이 있는데 장부에 없는 표는 어긋난 것으로 알린다.
줄이 모두 더 작은 표들에 있는 합본도 넘어간다. 두 표에 함께 있는 함수는 한 번만 알리고, copy 와 seen 은 두 표의 장부를 함께 고친다.

옛 CSS 는 표에 줄이 하나라도 있으면 규칙을 모두 새 CSS 와 견준다. 새 CSS 에 없는 규칙은 장부에 적힌 것만 일부러 뺀 것으로 친다.

이름은 ``파일:이름`` 이나 함수 이름, 옛 파일 경로로 적는다. 안 적으면 그 구역 모두다.
사람이 고친 함수는 이름을 적어야만 다시 옮긴다. 처음부터 새로 쓴 함수는 다시 옮기지 않는다.

종료 코드: 0 맞음(또는 적었음) · 1 어긋난 곳이 있거나 하지 못함.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from tools.qa.in_step_copy import copy_again  # noqa: E402
from tools.qa.in_step_gaps import AreaLook, Gap, unopened, wrong_syntax  # noqa: E402
from tools.qa.in_step_ledger import LEDGER, MOVES, NOT_TABLES, LedgerError, read_ledger  # noqa: E402
from tools.qa.in_step_now import Repo  # noqa: E402
from tools.qa.in_step_seen import Book, Refused, absent, folder_of  # noqa: E402
from tools.qa.in_step_styles import shown  # noqa: E402

WHY = """옛 코드와 새 코드가 어긋난 곳이 있습니다.

이 저장소에는 지금 같은 일을 하는 코드가 두 벌 있습니다. 직원이 쓰는 옛 코드와, 구역마다 새로 만들어 바꿔 끼울 새 코드(foms/areas · frontend)입니다.
옛 코드를 고쳤으면 새 코드도 똑같이 고쳐야, 새 코드로 바꾼 날 고친 것이 사라지지 않습니다. 아래 할 일을 마치고
장부(tools/qa/moves 의 seen.json)까지 함께 커밋하십시오."""


def look(root: Path = ROOT) -> dict[str, list[Gap]]:
    """구역 폴더마다 어긋난 곳. 장부가 없고 아직 옮긴 것도 없는 폴더는 뺀다.

    Raises:
        LedgerError: 장부를 읽을 수 없다.
    """
    repo = Repo(root)
    folders = sorted({path.parent for path in (root / MOVES).glob("*/*.json")})
    found = {folder.name: AreaLook(repo, folder.name, read_ledger(folder / LEDGER)).gaps() if (folder / LEDGER).is_file() else unopened(repo, folder.name)
             for folder in folders}
    return {name: gaps for name, gaps in found.items() if gaps or (root / MOVES / name / LEDGER).is_file()}


def report(found: dict[str, list[Gap]]) -> str:
    """어긋난 곳과 할 일."""
    lines = [WHY]
    for folder, gaps in found.items():
        if gaps:
            lines.append(f"\n[{folder}] {len(gaps)}곳")
        for number, gap in enumerate(gaps, 1):
            lines += [f"\n{number}. {gap.what}", *(f"   {line}" for line in gap.todo)]
    return "\n".join(lines)


def _look(root: Path) -> int:
    found = look(root)
    if any(found.values()):
        print(report(found))
        return 1
    waiting = sorted({path.parent.name for path in (root / MOVES).glob("*/*.json") if not path.name.endswith(NOT_TABLES)} - found.keys())
    print(f"옛 코드와 새 코드가 맞습니다. 본 구역: {' · '.join(found) or '없음'}")
    if waiting:
        print(f"아직 옛 코드에서 옮긴 것이 없어 보지 않은 구역: {' · '.join(waiting)}")
    return 0


def _seen(root: Path, args: argparse.Namespace) -> int:
    folder, table = folder_of(root, args.where)
    if table and args.names:
        table = []
    book = Book(root, folder, args.area)
    different, gaps = book.write([*table, *args.names])
    lost = absent(book.ledger, different)
    print(f"장부에 적었습니다: {MOVES}/{folder}/{LEDGER}")
    if lost:
        print("표에는 있는데 새 파일에 없는 이름입니다. 빠뜨린 것이면 `in_step.py copy <표> <이름>` 으로 옮기고, 일부러 뺀 것이면 표에서도 그 줄을 빼십시오.")
        print("\n".join(f"  {key}" for key in lost))
    if different := [key for key in different if key not in lost]:
        print("옛 코드와 글이 달라, 사람이 새로 쓴 것으로 적었습니다. 앞으로 옛 코드가 바뀌면 손으로 맞춰야 합니다. 그대로 옮긴 것이어야 하면 새 코드를 고친 뒤 seen 을 다시 돌리십시오.")
        print("\n".join(f"  {key}" for key in different))
    if book.left_out:
        print("옛 CSS 에는 있는데 새 CSS 에는 없는 규칙입니다. 빠뜨린 것이면 새 CSS 로 옮긴 뒤 seen 을 다시 돌리고, 일부러 뺀 것이면 그대로 두십시오.")
        print("\n".join(f"  {line}" for one in book.left_out for line in shown(one)))
    if gaps:
        print("\n아직 어긋난 곳이 남았습니다.\n" + report({folder: gaps}))
    return 1 if gaps else 0


def _copy(root: Path, args: argparse.Namespace) -> int:
    folder, table = folder_of(root, args.table)
    if not table:
        raise Refused(f"옮길 표를 적으십시오. 예: in_step.py copy {MOVES}/{folder}/<표>.json")
    return copy_again(Book(root, folder), table[0], args.names)


def main(argv: list[str] | None = None, root: Path = ROOT) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command")
    seen = commands.add_parser("seen", help="지금의 옛 코드를 확인한 것으로 장부에 적는다")
    seen.add_argument("where", help="구역 폴더 · 구역 이름 · 표")
    seen.add_argument("names", nargs="*")
    seen.add_argument("--area", default="", help="areas.py 의 구역 이름. 장부를 처음 만들거나 구역을 바꿀 때 적는다")
    copy = commands.add_parser("copy", help="그대로 옮긴 함수를 옛 코드에서 다시 옮긴다")
    copy.add_argument("table")
    copy.add_argument("names", nargs="*")
    args = parser.parse_args(argv)
    try:
        return {"seen": _seen, "copy": _copy}[args.command](root, args) if args.command else _look(root)
    except (Refused, LedgerError) as err:
        print(err)
    except SyntaxError as err:
        print(wrong_syntax(err))
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
