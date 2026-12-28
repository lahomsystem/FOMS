"""생산 목록 줄 누름 · 돌아오기(사장님 2026-12-22 "escape 시 눌렀던 그 라인으로 돌아가게 변경") — foms-production-row-return.js 약속."""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

from tests.support.production_open_home import HOME

ROOT = Path(__file__).resolve().parents[2]


def _read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def test_첫_화면과_작업_시트가_같은_파일을_싣는다():
    tag = "foms-production-row-return.js') }}"
    assert tag in _read("templates/production/partials/home_scripts.html")
    assert tag in _read("templates/production/sheet.html")
    assert "data-foms-prod-back" in _read("templates/production/sheet.html")


def test_높이는_링크가_아니라_줄_상자로_잰다():
    """재시공 · AS 카드 링크는 제 상자가 0 이라 링크로 재면 엉뚱한 곳으로 돌아간다."""
    js = _read("static/js/production/foms-production-row-return.js")
    assert "a.getBoundingClientRect()" not in js
    assert js.count("a.closest(ROW) || a") == 2


def _run(**want):
    node = shutil.which("node")
    assert node, "node must be on PATH for JS checks"
    proc = subprocess.run([node, str(ROOT / "tests/support/production_row_return_checks.js"), json.dumps({"home": HOME, **want})],
                          capture_output=True, text=True, encoding="utf-8", timeout=60, check=False)
    assert proc.returncode == 0, proc.stderr
    return json.loads(proc.stdout)


def test_생산으로_돌아오면_눌렀던_줄이_같은_높이에_온다():
    out = _run(back=True, pressedTop=306, freshTop=2490)
    assert out["opening"], "누른 줄에 표시가 붙어야 한다"
    assert out["backHref"] == f"{HOME}?day=2026-12-24"
    assert out["rowTop"] == 306 and out["scrolled"] == 2490 - 306


def test_다른_길로_온_첫_화면은_맨_위_그대로():
    out = _run(back=False, pressedTop=306, freshTop=2490)
    assert out["scrolled"] == 0


def test_손가락이_작은_단추로_끌려가면_줄을_연다():
    """사장님 2026-12-22 "한번에 잘 눌러지지가 않아" — 크롬이 가까운 '그 외 n건' 단추로 누름을 옮겨 작업 시트 대신 바뀐 것만 펼쳐졌다."""
    assert _run(pull={"at": [280, 67], "under": "row"}) == {"opened": 1, "stopped": True}


def test_단추를_정말_누르면_단추가_먹는다():
    for at, under in (([320, 67], "btn"), ([296, 67], "row"), (None, "row")):  # 글자 위 · 6px 안 빗나감 · 마우스(손가락 자리 없음)
        assert _run(pull={"at": at, "under": under}) == {"opened": 0, "stopped": False}, at
