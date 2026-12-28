"""시공자 휴무 신청 창을 싣는 줄: 옛 셸이 싣던 CSS 하나와 스크립트 자리에 새 묶음이 한 번씩 놓이는지 본다."""

from __future__ import annotations

import re
from pathlib import Path

from jinja2 import Environment, FileSystemLoader

ROOT = Path(__file__).resolve().parents[3]


def test_새_묶음을_문서마다_한_번만_싣는다() -> None:
    pages = Environment(loader=FileSystemLoader(ROOT / "templates"), autoescape=True)
    html = pages.get_template("dayoff/worker_assets.html").render(asset_url=lambda path: f"/static/{path}")

    assert re.findall(r"<[^/!][^>]*>", html) == [
        '<link rel="stylesheet" href="/static/dist/dayoff-worker.css">',
        # 화면을 갈아 끼워도 다시 돌지 않게 표시를 붙이고, 묶음이 ES 모듈이라 module 로 싣는다.
        '<script data-foms-run-once type="module" src="/static/dist/dayoff-worker.js">',
    ]
