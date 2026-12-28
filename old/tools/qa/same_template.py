"""옮긴 템플릿이 옛 템플릿과 같은지 증명하고, 증명하지 못한 것을 드러낸다.

    python -X utf8 tools/qa/same_template.py <옮길 표.json> [--old <깃 커밋 또는 폴더>] [--show]

``--old`` 를 안 적으면 지금 폴더에 남아 있는 옛 템플릿과 견준다. 옛 템플릿을 지운 뒤에는 지우기 전 커밋을 적는다.
표는 move_template.py 가 쓰는 그 표다. 양쪽의 include 를 모두 펼쳐 Jinja 구문 나무끼리 처음부터 끝까지 견준다.

판정
    같음            화면에 나오는 글자와 조건 · 반복 · 값이 모두 같다. Jinja 주석과 {{ }} 안의 빈칸은 화면에 안 나오니 보지 않는다.
    표대로만 다름   표에서 바꾼 템플릿 이름과 CSS · 스크립트를 싣는 줄만 다르다. 바뀐 줄을 사람이 한 번 보면 된다.
    빈칸만 다름     이어진 빈칸의 수만 다르다. 빈칸이 새로 생기거나 없어진 것, 따옴표나 <pre> · <script> 안의 빈칸은 다름이다.
    다름            어디가 다른지 옛 줄(-)과 새 줄(+)로 적는다. include 로 떼어 이름이 안 통하게 된 것도 여기에 든다.
    없어짐          새 파일이 없다.
    새것            새 폴더에 있는데 표에 없는 템플릿.

종료 코드: 0 견주기를 마침(다른 것이 있어도) · 1 표가 틀림.
"""
from __future__ import annotations

import argparse
import sys
from collections.abc import Iterable, Iterator
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from tools.qa.code_tree import Tree  # noqa: E402
from tools.qa.move_table import TableError  # noqa: E402
from tools.qa.same_code import old_tree  # noqa: E402
from tools.qa.template_judge import SAME, VERDICTS, Judge, Result, newcomers  # noqa: E402
from tools.qa.template_table import read_templates  # noqa: E402


def report(results: Iterable[Result], show: bool) -> Iterator[str]:
    """짝마다 한 줄. 같은 것은 ``show`` 일 때만 적는다."""
    for result in results:
        if result.verdict == SAME and not show:
            continue
        yield f"[{result.verdict}] {result.old} → {result.new}" if result.old else f"[{result.verdict}] {result.new}"
        limit = len(result.why) if show else 8
        yield from (f"      {line}" for line in result.why[:limit])
        if len(result.why) > limit:
            yield f"      … {len(result.why) - limit}줄 더 있음(--show 로 모두 보기)"


def summary(results: Iterable[Result], what: str = "템플릿") -> str:
    """맨 끝 한 줄."""
    results = list(results)
    olds = [result for result in results if result.old]
    counts = [(verdict, [r for r in results if r.verdict == verdict]) for verdict in VERDICTS]
    parts = " · ".join(f"{verdict} {len(found)}({sum(r.lines for r in found)}줄)" for verdict, found in counts if found)
    return f"옛 {what} {len(olds)}개({sum(r.lines for r in olds)}줄) 가운데 {parts or '견줄 것이 없음'}"


def main(argv: list[str] | None = None, root: Path = ROOT) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("table", type=Path)
    parser.add_argument("--old", default="", help="옛 템플릿이 있는 깃 커밋이나 폴더")
    parser.add_argument("--show", action="store_true", help="같은 것까지 모두, 다른 줄도 모두 보기")
    args = parser.parse_args(argv)
    new = Tree(root)
    try:
        old = old_tree(args.old, new)
        table = read_templates(args.table, old)
    except (TableError, LookupError) as err:
        print(err)
        return 1
    results = [*Judge(table, old, new).results(), *newcomers(table, new)]
    print("\n".join(report(results, args.show)))
    print("\n" + summary(results))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
