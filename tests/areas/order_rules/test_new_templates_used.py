"""새 화면 함수가 옛 템플릿을 그리지 않는지 본다. 옛것을 그리면 견주기는 옛 화면끼리 견주고 '같음'이라고 한다."""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
NAME = re.compile(r"""['"]([a-z_]+/[a-z0-9_/]+\.html)['"]""")


def test_new_views_draw_new_templates() -> None:
    files = sorted((ROOT / "foms/areas").glob("order_*/**/*.py"))
    drawn = [(path.relative_to(ROOT).as_posix(), name) for path in files for name in NAME.findall(path.read_text(encoding="utf-8"))]
    assert len(drawn) > 8
    assert [found for found in drawn if not found[1].startswith("order_")] == []
