"""CSS 를 옮기는 도구와 견주는 도구를 시험할 작은 저장소. 임시 폴더에 만든다."""
from __future__ import annotations

import json
from pathlib import Path

from tools.qa import move_css
from tools.qa.code_tree import Tree
from tools.qa.css_judge import StyleJudge
from tools.qa.css_table import read_styles

OLD, COMMON, NEW, MAIN = "static/css/board.css", "static/css/common.css", "frontend/board/css/page.css", "frontend/board/main.css"

#: 옛 CSS 한 벌. 도구가 틀리기 쉬운 것을 하나씩 넣었다.
BOARD = """/* 현황판 */
.bd-row { color: red; margin: 0 4px; }

/* 늦은 줄 */
.bd-row.is-late, .bd-row > .bd-cell:hover { color: blue !important; }
.bd-pic { background: url("../img/a.png") no-repeat; content: "} ; /* 글 */"; }
@media (max-width: 600px) {
  .bd-row { color: green; }
  @supports (display: grid) { .bd-cell { display: grid; gap: 4px 8px; } }
}
@keyframes bd-spin { from { opacity: 0; } to { opacity: 1; } }
.bd-tone-warm { animation: bd-spin 1s; }
.bd-old { color: gray; }
.bd-cell { color: black; padding-top: 1px; padding: 2px; }
"""
SHARED = ".cm-btn { color: red; }\n.cm-btn.is-on { color: blue; }\n.cm-chip { border: 0; }\n"
FILES = {
    OLD: BOARD, COMMON: SHARED, "static/img/a.png": "", MAIN: "/* 현황판. */\n@import './css/page.css';\n",
    "templates/board/page.html": """<ul class="bd-row {% if late %}is-late{% endif %} bd-tone-{{ tone }}"><li class="bd-cell cm-btn"></li></ul>
<div class="bd-pic"></div>\n""",
    "templates/other.html": '<b class="cm-chip"></b>\n',
}


def build(root: Path, moves: list[str] | None = None, files: dict[str, str] | None = None, **more: object) -> Path:
    """작은 저장소와 표를 만들고 표의 경로를 준다."""
    for name, text in {**FILES, **(files or {})}.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_bytes(text.encode("utf-8"))
    where = root / "table.json"
    where.write_text(json.dumps({"moves": {NEW: {"about": "현황판의 틀.", "from": moves or [OLD]}}, **more}, ensure_ascii=False), encoding="utf-8")
    return where


def moved(root: Path, moves: list[str] | None = None, files: dict[str, str] | None = None, **more: object) -> Path:
    """옮기는 도구로 옮긴 저장소의 표."""
    where = build(root, moves, files, **more)
    assert move_css.main([str(where), "--write"], root) == 0
    return where


def judged(root: Path, table: Path) -> list[tuple[str, str]]:
    """(판정, 까닭을 이은 글). 옛것에서 온 자리와 새것 모두."""
    tree = Tree(root)
    return [(result.verdict, "\n".join(result.why)) for result in StyleJudge(read_styles(table, tree), tree, tree).results()]


def order_only(root: Path, old: str, new: str) -> str:
    """옛 CSS 와 그 차례만 바꾼 CSS 를 견준 판정."""
    table = build(root, files={OLD: old, NEW: new})
    (verdict, _), = judged(root, table)
    return verdict
