"""옮긴 CSS 가 옛 CSS 와 같은지 규칙마다 증명하고, 증명하지 못한 것을 드러낸다.

    python -X utf8 tools/qa/same_css.py <옮길 표.json> [--old <깃 커밋 또는 폴더>] [--show]

``--old`` 를 안 적으면 지금 폴더에 남아 있는 옛 CSS 와 견준다. 옛 CSS 를 지운 뒤에는 지우기 전 커밋을 적는다.
표는 move_css.py 가 쓰는 그 표다. 새 CSS 는 구역의 main.css 가 싣는 차례대로 @import 를 펼쳐 읽는다.

판정
    같음            규칙의 조건(@media 등) · 선택자 · 선언과 선언의 차례가 모두 같다. 주석과 줄바꿈, 이어진 빈칸은 보지 않는다.
    표대로만 다름   새 폴더에 맞춰 url() 의 길만 다르고, 가리키는 파일은 같다.
    차례만 다름     규칙은 모두 같은데, 같은 요소에 같은 속성을 주는 두 규칙의 차례가 뒤집혀 화면이 달라질 수 있다.
    다름            조건이나 선택자나 선언이 다르다. 옛것(-)과 새것(+)을 적는다.
    없어짐          새 CSS 에 그 규칙이 없다.
    새것            새 CSS 에만 있는 규칙.

종료 코드: 0 견주기를 마침(다른 것이 있어도) · 1 표가 틀림.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from tools.qa.code_tree import Tree  # noqa: E402
from tools.qa.css_judge import StyleJudge  # noqa: E402
from tools.qa.css_table import read_styles  # noqa: E402
from tools.qa.move_table import TableError  # noqa: E402
from tools.qa.same_code import old_tree  # noqa: E402
from tools.qa.same_template import report, summary  # noqa: E402


def main(argv: list[str] | None = None, root: Path = ROOT) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("table", type=Path)
    parser.add_argument("--old", default="", help="옛 CSS 가 있는 깃 커밋이나 폴더")
    parser.add_argument("--show", action="store_true", help="같은 것까지 모두, 다른 줄도 모두 보기")
    args = parser.parse_args(argv)
    new = Tree(root)
    try:
        old = old_tree(args.old, new)
        judge = StyleJudge(read_styles(args.table, old), old, new)
    except (TableError, LookupError) as err:
        print(err)
        return 1
    results = judge.results()
    print("\n".join(report(results, args.show)))
    if judge.notes:
        print("\n눈으로 볼 것\n" + "\n".join(f"  - {line}" for line in judge.notes))
    print("\n" + summary(results, "CSS"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
